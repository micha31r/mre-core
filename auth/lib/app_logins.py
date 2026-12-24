import base64
from datetime import timedelta
from uuid import UUID

from psycopg import Connection
from psycopg.rows import DictRow

from mre_auth.tokens import create_token, hash_token


CODE_LIFETIME = timedelta(minutes=2)


def start_app_login(connection: Connection[DictRow], account_id: UUID, code_challenge: str) -> str:
    """
    Return a code that lets the app that made the challenge log in to the account.
    """
    code = create_token()

    # A challenge is the verifier's SHA-256 hash in base64url, without the padding.
    verifier_hash = base64.urlsafe_b64decode(f"{code_challenge}=")

    connection.execute(
        """
        INSERT INTO app_logins (account_id, code_hash, verifier_hash, expires_at)
        VALUES (%s, %s, %s, now() + %s)
        ON CONFLICT (account_id) DO UPDATE SET
            code_hash = excluded.code_hash,
            verifier_hash = excluded.verifier_hash,
            expires_at = excluded.expires_at
        """,
        [
            account_id,
            hash_token(code),
            verifier_hash,
            CODE_LIFETIME,
        ],
    )
    return code


def finish_app_login(
    connection: Connection[DictRow],
    code: str,
    code_verifier: str,
) -> UUID | None:
    """
    Use up the code and return its account, or return None if the code or the
    verifier is wrong, or the code has expired.
    """
    row = connection.execute(
        """
        DELETE FROM app_logins
        WHERE code_hash = %s AND verifier_hash = %s AND expires_at > now()
        RETURNING account_id
        """,
        [
            hash_token(code),
            hash_token(code_verifier),
        ],
    ).fetchone()

    if row is None:
        return None

    account_id: UUID = row["account_id"]
    return account_id
