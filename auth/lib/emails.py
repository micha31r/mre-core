import smtplib
from datetime import timedelta
from email.message import EmailMessage
from typing import Literal
from uuid import UUID

from psycopg import Connection
from psycopg.rows import DictRow

from auth_library.accounts import hash_password
from auth_library.settings import require_setting
from auth_library.tokens import create_token, hash_token


EMAIL_TOKEN_LIFETIME = timedelta(hours=1)

# Stops the service from being used to flood an inbox.
TIME_BETWEEN_EMAILS = timedelta(minutes=1)

ConfirmResult = Literal["confirmed", "wrong_token", "email_taken"]


def send_email(to_address: str, subject: str, text: str) -> None:
    message = EmailMessage()
    message["From"] = require_setting("EMAIL_FROM")
    message["To"] = to_address
    message["Subject"] = subject
    message.set_content(text)

    port = int(require_setting("SMTP_PORT"))

    with smtplib.SMTP(require_setting("SMTP_HOST"), port, timeout=10) as server:
        server.starttls()
        server.login(require_setting("SMTP_USERNAME"), require_setting("SMTP_PASSWORD"))
        server.send_message(message)


def send_verification_code(connection: Connection[DictRow], account_id: UUID, email: str) -> None:
    """
    Email a code that confirms a new account, at most once a minute.
    """

    if _was_sent_recently(connection, account_id, "email_verification"):
        return

    token = _create_email_token(connection, account_id, "email_verification", None)
    app_name = require_setting("APP_NAME")

    send_email(
        email,
        f"Confirm your {app_name} email",
        f"Use this code to confirm your email address within an hour:\n\n{token}\n\n"
        "If you did not sign up, ignore this email.",
    )


def request_password_reset(connection: Connection[DictRow], email: str) -> None:
    """
    Email a reset code if the account exists, at most once a minute. Do nothing
    otherwise, so the response does not show which emails have an account.
    """
    account = connection.execute(
        "SELECT id, email FROM accounts WHERE email = %s",
        [email.lower()],
    ).fetchone()

    if account is None or _was_sent_recently(connection, account["id"], "password_reset"):
        return

    token = _create_email_token(connection, account["id"], "password_reset", None)
    app_name = require_setting("APP_NAME")

    send_email(
        account["email"],
        f"Reset your {app_name} password",
        f"Use this code to reset your password within an hour:\n\n{token}\n\n"
        "If you did not ask for this, ignore this email.",
    )


def reset_password(connection: Connection[DictRow], token: str, new_password: str) -> bool:
    """
    Set a new password and end every session, or return False if the code is wrong
    or has expired. The code also confirms the email, and two-factor
    authentication stays on.
    """
    row = connection.execute(
        """
        DELETE FROM email_tokens
        WHERE token_hash = %s AND purpose = 'password_reset' AND expires_at > now()
        RETURNING account_id
        """,
        [hash_token(token)],
    ).fetchone()

    if row is None:
        return False

    connection.execute(
        "UPDATE accounts SET password_hash = %s, email_verified = true WHERE id = %s",
        [
            hash_password(new_password),
            row["account_id"],
        ],
    )
    connection.execute("DELETE FROM sessions WHERE account_id = %s", [row["account_id"]])
    connection.execute("DELETE FROM pending_logins WHERE account_id = %s", [row["account_id"]])
    return True


def request_email_change(
    connection: Connection[DictRow],
    account_id: UUID,
    new_email: str,
) -> bool:
    """
    Email a confirmation code to the new address, or return False if it already
    has an account.
    """
    new_email = new_email.lower()

    taken = connection.execute(
        "SELECT FROM accounts WHERE email = %s",
        [new_email],
    ).fetchone()

    if taken is not None:
        return False

    token = _create_email_token(connection, account_id, "email_change", new_email)
    app_name = require_setting("APP_NAME")

    send_email(
        new_email,
        f"Confirm your new {app_name} email",
        f"Use this code to confirm your new email address within an hour:\n\n{token}\n\n"
        "If you did not ask for this, ignore this email.",
    )
    return True


def confirm_email(connection: Connection[DictRow], token: str) -> ConfirmResult:
    """
    Confirm the email of a new account, or switch an account to its new email.
    """
    row = connection.execute(
        """
        DELETE FROM email_tokens
        WHERE token_hash = %s
            AND purpose IN ('email_verification', 'email_change')
            AND expires_at > now()
        RETURNING account_id, purpose, new_email
        """,
        [hash_token(token)],
    ).fetchone()

    if row is None:
        return "wrong_token"

    if row["purpose"] == "email_verification":
        connection.execute(
            "UPDATE accounts SET email_verified = true WHERE id = %s",
            [row["account_id"]],
        )
        return "confirmed"

    result = connection.execute(
        """
        UPDATE accounts SET email = %(new_email)s
        WHERE id = %(account_id)s
            AND NOT EXISTS (SELECT FROM accounts WHERE email = %(new_email)s)
        """,
        row,
    )

    if result.rowcount == 0:
        return "email_taken"

    return "confirmed"


def _was_sent_recently(connection: Connection[DictRow], account_id: UUID, purpose: str) -> bool:
    row = connection.execute(
        """
        SELECT
        FROM email_tokens
        WHERE account_id = %s AND purpose = %s AND created_at > now() - %s
        """,
        [
            account_id,
            purpose,
            TIME_BETWEEN_EMAILS,
        ],
    ).fetchone()
    return row is not None


def _create_email_token(
    connection: Connection[DictRow],
    account_id: UUID,
    purpose: str,
    new_email: str | None,
) -> str:
    token = create_token()

    connection.execute(
        """
        INSERT INTO email_tokens (token_hash, account_id, purpose, new_email, expires_at)
        VALUES (%s, %s, %s, %s, now() + %s)
        """,
        [
            hash_token(token),
            account_id,
            purpose,
            new_email,
            EMAIL_TOKEN_LIFETIME,
        ],
    )
    return token
