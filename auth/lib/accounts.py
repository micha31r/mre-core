import os
from collections.abc import Callable
from datetime import timedelta
from typing import Literal
from uuid import UUID

from nacl.exceptions import InvalidkeyError
from nacl.pwhash import argon2id
from psycopg import Connection
from psycopg.rows import DictRow

from mre_auth.tokens import create_token, hash_token


SESSION_LIFETIME = timedelta(days=30)

# Stops someone from guessing a password, while leaving its owner enough tries to
# log in after a reset, which starts the count again.
MOST_WRONG_PASSWORDS_PER_HOUR = 100

# An account is created once its email is confirmed.
AccountEvent = Literal["account.created", "account.deleted"]
AccountListener = Callable[[AccountEvent], None]

_account_listener: AccountListener | None = None


def set_account_listener(listener: AccountListener) -> None:
    """
    Call this function after an account is created or deleted, such as to count
    them. It runs once the response is sent.
    """
    global _account_listener
    _account_listener = listener


def tell_account_listener(event: AccountEvent) -> None:

    if _account_listener is not None:
        _account_listener(event)


def hash_password(password: str) -> str:
    return argon2id.str(password.encode()).decode()


def is_password_right(password_hash: str, password: str) -> bool:
    try:
        return argon2id.verify(password_hash.encode(), password.encode())
    except InvalidkeyError:
        return False


def is_sign_up_open() -> bool:
    """
    Return True only when the SIGN_UP setting is "open" or not set. Any other
    value, such as "closed" or a typo, closes sign-up, so a mistake cannot leave
    a private service open.
    """
    return os.environ.get("SIGN_UP", "open").strip().lower() == "open"


def sign_up(connection: Connection[DictRow], email: str, password: str) -> UUID | None:
    """
    Create an account and return its ID, or None if a confirmed account has the
    email. An unconfirmed account with the email gets the new password instead,
    and stops being an admin, because whoever made it could not prove they own
    the address.
    """
    account = connection.execute(
        """
        INSERT INTO accounts (email, password_hash)
        VALUES (%s, %s)
        ON CONFLICT (email) DO UPDATE SET password_hash = excluded.password_hash, is_admin = false
        WHERE NOT accounts.email_verified
        RETURNING id
        """,
        [
            email.lower(),
            hash_password(password),
        ],
    ).fetchone()

    if account is None:
        return None

    account_id: UUID = account["id"]
    return account_id


def is_email_verified(connection: Connection[DictRow], account_id: UUID) -> bool:
    account = connection.execute(
        "SELECT email_verified FROM accounts WHERE id = %s",
        [account_id],
    ).fetchone()
    assert account is not None

    verified: bool = account["email_verified"]
    return verified


def find_account_by_password(
    connection: Connection[DictRow],
    email: str,
    password: str,
) -> UUID | None:
    """
    Return the account with this email and password, or None if either is wrong.
    """
    account = connection.execute(
        "SELECT id, password_hash FROM accounts WHERE email = %s",
        [email.lower()],
    ).fetchone()

    if account is None:
        # Hashing takes as long as verifying, so the response time does not show
        # which emails have an account.
        hash_password(password)
        return None

    if not is_password_right(account["password_hash"], password):
        return None

    account_id: UUID = account["id"]
    return account_id


def has_too_many_wrong_passwords(connection: Connection[DictRow], email: str) -> bool:
    """
    Return whether the email had too many wrong passwords in the last hour. Until
    the request ends, others with the same email wait here, so that guesses sent at
    once are counted one at a time.
    """
    email_hash = hash_token(email.lower())
    connection.execute(
        "SELECT pg_advisory_xact_lock(hashtextextended(encode(%s, 'hex'), 0))",
        [email_hash],
    )

    row = connection.execute(
        """
        SELECT count(*) AS failures
        FROM wrong_passwords
        WHERE email_hash = %s AND failed_at > now() - interval '1 hour'
        """,
        [email_hash],
    ).fetchone()
    assert row is not None

    failures: int = row["failures"]
    return failures >= MOST_WRONG_PASSWORDS_PER_HOUR


def record_wrong_password(connection: Connection[DictRow], email: str) -> None:
    """
    Count a wrong password. This commits at once, because the request then fails,
    and a failed request saves nothing.
    """
    connection.execute("DELETE FROM wrong_passwords WHERE failed_at < now() - interval '1 hour'")
    connection.execute(
        "INSERT INTO wrong_passwords (email_hash) VALUES (%s)",
        [hash_token(email.lower())],
    )
    connection.commit()


def check_password(connection: Connection[DictRow], account_id: UUID, password: str) -> bool:
    account = connection.execute(
        "SELECT password_hash FROM accounts WHERE id = %s",
        [account_id],
    ).fetchone()
    assert account is not None
    return is_password_right(account["password_hash"], password)


def create_session(connection: Connection[DictRow], account_id: UUID) -> str:
    session_token = create_token()

    connection.execute(
        "DELETE FROM sessions WHERE account_id = %s AND expires_at <= now()",
        [account_id],
    )
    connection.execute(
        "INSERT INTO sessions (token_hash, account_id, expires_at) VALUES (%s, %s, now() + %s)",
        [
            hash_token(session_token),
            account_id,
            SESSION_LIFETIME,
        ],
    )
    return session_token


def log_out(connection: Connection[DictRow], session_token: str) -> None:
    connection.execute(
        "DELETE FROM sessions WHERE token_hash = %s",
        [hash_token(session_token)],
    )


def find_account_id(connection: Connection[DictRow], session_token: str) -> UUID | None:
    session = connection.execute(
        "SELECT account_id FROM sessions WHERE token_hash = %s AND expires_at > now()",
        [hash_token(session_token)],
    ).fetchone()

    if session is None:
        return None

    account_id: UUID = session["account_id"]
    return account_id


def find_email(connection: Connection[DictRow], account_id: UUID) -> str:
    account = connection.execute(
        "SELECT email FROM accounts WHERE id = %s",
        [account_id],
    ).fetchone()
    assert account is not None

    email: str = account["email"]
    return email


def is_admin(connection: Connection[DictRow], account_id: UUID) -> bool:
    account = connection.execute(
        "SELECT is_admin FROM accounts WHERE id = %s",
        [account_id],
    ).fetchone()
    assert account is not None

    admin: bool = account["is_admin"]
    return admin


def delete_account(connection: Connection[DictRow], account_id: UUID) -> None:
    """
    Delete the account and every row that references it, with its sessions.
    """
    connection.execute("DELETE FROM accounts WHERE id = %s", [account_id])


def change_password(
    connection: Connection[DictRow],
    account_id: UUID,
    new_password: str,
    current_session_token: str,
) -> None:
    """
    Set a new password and end every other session of the account.
    """
    connection.execute(
        "UPDATE accounts SET password_hash = %s WHERE id = %s",
        [
            hash_password(new_password),
            account_id,
        ],
    )
    connection.execute(
        "DELETE FROM sessions WHERE account_id = %s AND token_hash != %s",
        [
            account_id,
            hash_token(current_session_token),
        ],
    )
    connection.execute("DELETE FROM app_logins WHERE account_id = %s", [account_id])
