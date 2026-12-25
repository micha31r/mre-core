import os
from datetime import timedelta
from uuid import UUID

from nacl.exceptions import InvalidkeyError
from nacl.pwhash import argon2id
from psycopg import Connection
from psycopg.rows import DictRow

from mre_auth.tokens import create_token, hash_token


SESSION_LIFETIME = timedelta(days=30)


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
