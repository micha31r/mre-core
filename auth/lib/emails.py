import smtplib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from email.message import EmailMessage
from typing import Literal
from uuid import UUID

from psycopg import Connection
from psycopg.rows import DictRow

from mre_auth.accounts import hash_password
from mre_auth.settings import require_setting
from mre_auth.tokens import create_token, hash_token


EMAIL_TOKEN_LIFETIME = timedelta(hours=1)

# Stops the service from being used to flood an inbox.
TIME_BETWEEN_EMAILS = timedelta(minutes=1)

ConfirmResult = Literal["confirmed", "wrong_token", "email_taken"]
EmailPurpose = Literal["email_verification", "email_change", "password_reset"]


@dataclass
class Email:
    subject: str
    text: str


class EmailNotSentError(Exception):
    pass


# A sender takes the address, subject and text. A writer takes the purpose and
# the code, and returns the email.
EmailSender = Callable[[str, str, str], None]
EmailWriter = Callable[[EmailPurpose, str], Email]


def send_email_with_smtp(to_address: str, subject: str, text: str) -> None:
    message = EmailMessage()
    message["From"] = require_setting("EMAIL_FROM")
    message["To"] = to_address
    message["Subject"] = subject
    message.set_content(text)

    port = int(require_setting("SMTP_PORT"))

    try:
        with smtplib.SMTP(require_setting("SMTP_HOST"), port, timeout=10) as server:
            server.starttls()
            server.login(require_setting("SMTP_USERNAME"), require_setting("SMTP_PASSWORD"))
            server.send_message(message)
    except (smtplib.SMTPException, OSError) as error:
        raise EmailNotSentError(str(error)) from error


def write_default_email(purpose: EmailPurpose, code: str) -> Email:
    app_name = require_setting("APP_NAME")

    if purpose == "email_verification":
        subject = f"Confirm your {app_name} email"
        request = "confirm your email address"
        ignore_unless = "If you did not sign up"
    elif purpose == "email_change":
        subject = f"Confirm your new {app_name} email"
        request = "confirm your new email address"
        ignore_unless = "If you did not ask for this"
    else:
        subject = f"Reset your {app_name} password"
        request = "reset your password"
        ignore_unless = "If you did not ask for this"

    instruction = f"Use this code to {request} within an hour:"
    warning = f"{ignore_unless}, ignore this email."
    text = f"{instruction}\n\n{code}\n\n{warning}"
    return Email(subject=subject, text=text)


_email_sender: EmailSender = send_email_with_smtp
_email_writer: EmailWriter = write_default_email


def set_email_sender(sender: EmailSender) -> None:
    """
    Send emails with this function instead of SMTP, such as with an email
    provider's API. It raises EmailNotSentError when sending fails.
    """
    global _email_sender
    _email_sender = sender


def set_email_writer(writer: EmailWriter) -> None:
    """
    Write emails with this function instead of the default text. The email has to
    contain the code.
    """
    global _email_writer
    _email_writer = writer


def _send_code(to_address: str, purpose: EmailPurpose, code: str) -> None:
    email = _email_writer(purpose, code)
    _email_sender(to_address, email.subject, email.text)


def send_verification_code(connection: Connection[DictRow], account_id: UUID, email: str) -> None:
    """
    Email a code that confirms a new account, at most once a minute.
    """

    if _was_sent_recently(connection, account_id, "email_verification"):
        return

    token = _create_email_token(connection, account_id, "email_verification", None)
    _send_code(email, "email_verification", token)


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
    _send_code(account["email"], "password_reset", token)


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
    _send_code(new_email, "email_change", token)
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


def _was_sent_recently(
    connection: Connection[DictRow],
    account_id: UUID,
    purpose: EmailPurpose,
) -> bool:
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
    purpose: EmailPurpose,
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
