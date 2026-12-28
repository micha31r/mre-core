import hmac, os, secrets, smtplib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from email.message import EmailMessage
from typing import Literal
from uuid import UUID

from fastapi import HTTPException
from psycopg import Connection
from psycopg.rows import DictRow

from mre_auth.accounts import hash_password
from mre_auth.settings import require_setting
from mre_auth.tokens import create_code, hash_code, hash_token


# A code that confirms an email is six digits. It can be guessed, so it stops
# working after a few wrong tries, and an account gets only a few codes a day for
# each purpose. Together that allows at most 25 guesses a day, out of a million
# possible codes.
CONFIRMATION_LIFETIME = timedelta(minutes=15)
MOST_FAILED_ATTEMPTS = 5
MOST_CODES_PER_DAY = 5

# A reset code cannot be guessed, so wrong tries do not end it. It outlasts the
# daily limit on codes, so asking for them all cannot lock the owner out.
RESET_LIFETIME = timedelta(days=1)

# Stops the service from being used to flood an inbox.
TIME_BETWEEN_EMAILS = timedelta(minutes=1)

MIDNIGHT = "date_trunc('day', now(), 'UTC')"

ConfirmResult = Literal["account_created", "confirmed", "wrong_code", "email_taken"]
ResetResult = Literal["account_created", "password_changed", "wrong_code"]
EmailChangeResult = Literal["sent", "email_taken", "too_soon"]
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
        request = "confirm your email address within 15 minutes"
        ignore_unless = "If you did not sign up"
    elif purpose == "email_change":
        subject = f"Confirm your new {app_name} email"
        request = "confirm your new email address within 15 minutes"
        ignore_unless = "If you did not ask for this"
    else:
        subject = f"Reset your {app_name} password"
        request = "reset your password within a day"
        ignore_unless = "If you did not ask for this"

    instruction = f"Use this code to {request}:"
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


def has_sent_most_sign_up_emails(connection: Connection[DictRow]) -> bool:
    """
    Return whether today's confirmation emails reached the DAILY_SIGN_UP_EMAILS
    setting, which keeps strangers from using up the email provider's quota.
    """
    row = connection.execute(
        f"""
        SELECT coalesce(sum(codes_sent_today), 0) AS sent
        FROM email_codes
        WHERE purpose = 'email_verification' AND created_at >= {MIDNIGHT}
        """
    ).fetchone()
    assert row is not None

    sent: int = row["sent"]
    return sent >= int(os.environ.get("DAILY_SIGN_UP_EMAILS", "100"))


def send_verification_code(connection: Connection[DictRow], account_id: UUID, email: str) -> None:
    """
    Email a code that confirms a new account, within the limits of _send_new_code.
    """
    _send_new_code(connection, account_id, "email_verification", email)


def request_password_reset(connection: Connection[DictRow], email: str) -> None:
    """
    Email a reset code if the account exists, within the limits of
    _send_new_code. Do nothing otherwise, so the response does not show which
    emails have an account.
    """
    account = connection.execute(
        "SELECT id, email FROM accounts WHERE email = %s",
        [email.lower()],
    ).fetchone()

    if account is not None:
        _send_new_code(connection, account["id"], "password_reset", account["email"])


def reset_password(
    connection: Connection[DictRow],
    email: str,
    code: str,
    new_password: str,
) -> ResetResult:
    """
    Set a new password and end every session, unless the code is wrong or has
    expired. The code also confirms the email, and two-factor authentication
    stays on.
    """
    used_code = connection.execute(
        """
        UPDATE email_codes SET expires_at = '-infinity'
        FROM accounts
        WHERE accounts.id = email_codes.account_id
            AND accounts.email = %s
            AND email_codes.purpose = 'password_reset'
            AND email_codes.code_hash = %s
            AND email_codes.expires_at > now()
        RETURNING email_codes.account_id
        """,
        [
            email.lower(),
            hash_code(code),
        ],
    ).fetchone()

    if used_code is None:
        return "wrong_code"

    account_id = used_code["account_id"]
    is_new = _confirm_account(connection, account_id)

    connection.execute(
        "UPDATE accounts SET password_hash = %s WHERE id = %s",
        [
            hash_password(new_password),
            account_id,
        ],
    )
    connection.execute("DELETE FROM sessions WHERE account_id = %s", [account_id])
    connection.execute("DELETE FROM pending_logins WHERE account_id = %s", [account_id])
    connection.execute("DELETE FROM app_logins WHERE account_id = %s", [account_id])
    connection.execute(
        "DELETE FROM wrong_passwords WHERE email_hash = %s",
        [hash_token(email.lower())],
    )
    return "account_created" if is_new else "password_changed"


def resend_verification_code(connection: Connection[DictRow], email: str) -> None:
    """
    Email a new confirmation code if the email has an unconfirmed account. Do
    nothing otherwise, so the response does not show which emails have an account.
    """
    account = connection.execute(
        "SELECT id, email FROM accounts WHERE email = %s AND NOT email_verified",
        [email.lower()],
    ).fetchone()

    if account is not None:
        send_verification_code(connection, account["id"], account["email"])


def request_email_change(
    connection: Connection[DictRow],
    account_id: UUID,
    new_email: str,
) -> EmailChangeResult:
    """
    Email a confirmation code to the new address, unless it already has an account
    or the account asked too often.
    """
    new_email = new_email.lower()

    taken = connection.execute(
        "SELECT FROM accounts WHERE email = %s",
        [new_email],
    ).fetchone()

    if taken is not None:
        return "email_taken"

    if not _send_new_code(connection, account_id, "email_change", new_email):
        return "too_soon"

    return "sent"


def confirm_email(connection: Connection[DictRow], email: str, code: str) -> ConfirmResult:
    """
    Confirm the email of a new account, or switch an account to the new email that
    the code was sent to.
    """
    email = email.lower()

    rows = connection.execute(
        """
        SELECT email_codes.account_id, email_codes.purpose, email_codes.code_hash
        FROM email_codes
        JOIN accounts ON accounts.id = email_codes.account_id
        WHERE email_codes.expires_at > now()
            AND email_codes.failed_attempts < %(most_failed_attempts)s
            AND (
                (email_codes.purpose = 'email_verification' AND accounts.email = %(email)s)
                OR (email_codes.purpose = 'email_change' AND email_codes.new_email = %(email)s)
            )
        ORDER BY email_codes.account_id, email_codes.purpose
        FOR UPDATE OF email_codes
        """,
        {
            "email": email,
            "most_failed_attempts": MOST_FAILED_ATTEMPTS,
        },
    ).fetchall()

    matching_row = _use_code(connection, rows, code)

    if matching_row is None:
        return "wrong_code"

    if matching_row["purpose"] == "email_verification":
        is_new = _confirm_account(connection, matching_row["account_id"])
        return "account_created" if is_new else "confirmed"

    result = connection.execute(
        """
        UPDATE accounts SET email = %(email)s
        WHERE id = %(account_id)s
            AND NOT EXISTS (SELECT FROM accounts WHERE email = %(email)s)
        """,
        {
            "email": email,
            "account_id": matching_row["account_id"],
        },
    )

    if result.rowcount == 0:
        return "email_taken"

    return "confirmed"


def _confirm_account(connection: Connection[DictRow], account_id: UUID) -> bool:
    """
    Confirm the account, and return whether it was not confirmed before.
    """
    result = connection.execute(
        "UPDATE accounts SET email_verified = true WHERE id = %s AND NOT email_verified",
        [account_id],
    )
    return result.rowcount == 1


def _use_code(connection: Connection[DictRow], rows: list[DictRow], code: str) -> DictRow | None:
    """
    End the code that matches and return its row, or count a wrong try for each
    code that was checked and return None. The rows have to be locked, so that
    guesses sent at once are counted one at a time.

    Counting commits at once, because the request then fails, and a failed
    request saves nothing.
    """
    code_hash = hash_code(code)

    for row in rows:
        if hmac.compare_digest(row["code_hash"], code_hash):
            connection.execute(
                """
                UPDATE email_codes SET expires_at = '-infinity'
                WHERE account_id = %s AND purpose = %s
                """,
                [
                    row["account_id"],
                    row["purpose"],
                ],
            )
            return row

    for row in rows:
        connection.execute(
            """
            UPDATE email_codes SET failed_attempts = failed_attempts + 1
            WHERE account_id = %s AND purpose = %s
            """,
            [
                row["account_id"],
                row["purpose"],
            ],
        )

    if rows:
        connection.commit()

    return None


def _send_new_code(
    connection: Connection[DictRow],
    account_id: UUID,
    purpose: EmailPurpose,
    to_address: str,
) -> bool:
    """
    Email a new code for the purpose, which replaces any earlier one.
    Change nothing and return False if a code went out less than a minute ago, or
    the account had its codes for today. One statement does both, so requests sent
    at once cannot all get a code.
    """
    if purpose == "password_reset":
        code = create_code()
        lifetime = RESET_LIFETIME
    else:
        code = f"{secrets.randbelow(1_000_000):06d}"
        lifetime = CONFIRMATION_LIFETIME

    result = connection.execute(
        f"""
        INSERT INTO email_codes (
            account_id, purpose, code_hash, new_email, codes_sent_today, expires_at
        )
        VALUES (%s, %s, %s, %s, 1, now() + %s)
        ON CONFLICT (account_id, purpose) DO UPDATE SET
            code_hash = excluded.code_hash,
            new_email = excluded.new_email,
            failed_attempts = 0,
            codes_sent_today = CASE
                WHEN email_codes.created_at >= {MIDNIGHT} THEN email_codes.codes_sent_today + 1
                ELSE 1
            END,
            created_at = now(),
            expires_at = excluded.expires_at
        WHERE email_codes.created_at <= now() - %s
            AND (email_codes.created_at < {MIDNIGHT} OR email_codes.codes_sent_today < %s)
        """,
        [
            account_id,
            purpose,
            hash_code(code),
            to_address if purpose == "email_change" else None,
            lifetime,
            TIME_BETWEEN_EMAILS,
            MOST_CODES_PER_DAY,
        ],
    )

    if result.rowcount == 0:
        return False

    email = _email_writer(purpose, code)

    try:
        _email_sender(to_address, email.subject, email.text)
    except EmailNotSentError:
        raise HTTPException(502, "The email could not be sent. Try again.")

    return True
