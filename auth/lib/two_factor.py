import hmac, secrets, time
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from psycopg import Connection
from psycopg.rows import DictRow
from pyotp import random_base32
from pyotp.totp import TOTP

from mre_auth.settings import require_setting
from mre_auth.tokens import create_token, hash_token


PENDING_LOGIN_LIFETIME = timedelta(minutes=5)

# A six-digit code can be guessed, so a login is cancelled after a few wrong ones,
# and an account gets only a few wrong second steps an hour across all logins.
MOST_FAILED_ATTEMPTS = 5
MOST_FAILURES_PER_HOUR = 10

RECOVERY_CODE_COUNT = 10
RECOVERY_CODE_ALPHABET = "abcdefghijklmnopqrstuvwxyz234567"


@dataclass
class PendingLogin:
    account_id: UUID

    # None until a passkey login has started.
    passkey_challenge: bytes | None


def list_methods(connection: Connection[DictRow], account_id: UUID) -> list[str]:
    """
    Return the second steps the account has turned on, from "totp" and "passkey".
    Empty means two-factor authentication is off.
    """
    row = connection.execute(
        """
        SELECT
            totp_enabled,
            EXISTS (SELECT FROM passkeys WHERE account_id = accounts.id) AS has_passkeys
        FROM accounts
        WHERE id = %s
        """,
        [account_id],
    ).fetchone()
    assert row is not None
    methods = []

    if row["totp_enabled"]:
        methods.append("totp")

    if row["has_passkeys"]:
        methods.append("passkey")

    return methods


def start_pending_login(connection: Connection[DictRow], account_id: UUID) -> str:
    token = create_token()

    connection.execute(
        """
        INSERT INTO pending_logins (token_hash, account_id, expires_at)
        VALUES (%s, %s, now() + %s)
        """,
        [
            hash_token(token),
            account_id,
            PENDING_LOGIN_LIFETIME,
        ],
    )
    return token


def find_pending_login(connection: Connection[DictRow], token: str) -> PendingLogin | None:
    """
    Return the login, and lock its account until the request ends, so that second
    steps sent at once are checked and counted one at a time.
    """
    connection.execute(
        """
        SELECT
        FROM accounts
        WHERE id = (SELECT account_id FROM pending_logins WHERE token_hash = %s)
        FOR NO KEY UPDATE
        """,
        [hash_token(token)],
    )

    # Reads the login after the wait for the lock, during which it may have ended.
    row = connection.execute(
        """
        SELECT account_id, passkey_challenge
        FROM pending_logins
        WHERE token_hash = %s AND expires_at > now()
        """,
        [hash_token(token)],
    ).fetchone()

    if row is None:
        return None

    return PendingLogin(row["account_id"], row["passkey_challenge"])


def save_passkey_challenge(connection: Connection[DictRow], token: str, challenge: bytes) -> None:
    connection.execute(
        "UPDATE pending_logins SET passkey_challenge = %s WHERE token_hash = %s",
        [
            challenge,
            hash_token(token),
        ],
    )


def has_too_many_failures(connection: Connection[DictRow], account_id: UUID) -> bool:
    row = connection.execute(
        """
        SELECT count(*) AS failures
        FROM second_step_failures
        WHERE account_id = %s AND failed_at > now() - interval '1 hour'
        """,
        [account_id],
    ).fetchone()
    assert row is not None

    failures: int = row["failures"]
    return failures >= MOST_FAILURES_PER_HOUR


def record_failed_attempt(connection: Connection[DictRow], token: str, account_id: UUID) -> None:
    """
    Count a wrong second step for the login and for the account, and cancel the
    login after its last allowed try.

    This commits at once, because the request then fails, and a failed request
    saves nothing.
    """
    connection.execute(
        """
        DELETE FROM second_step_failures
        WHERE account_id = %s AND failed_at < now() - interval '1 day'
        """,
        [account_id],
    )
    connection.execute(
        "INSERT INTO second_step_failures (account_id) VALUES (%s)",
        [account_id],
    )
    connection.execute(
        "UPDATE pending_logins SET failed_attempts = failed_attempts + 1 WHERE token_hash = %s",
        [hash_token(token)],
    )
    connection.execute(
        "DELETE FROM pending_logins WHERE token_hash = %s AND failed_attempts >= %s",
        [
            hash_token(token),
            MOST_FAILED_ATTEMPTS,
        ],
    )
    connection.commit()


def end_pending_login(connection: Connection[DictRow], token: str) -> None:
    connection.execute(
        "DELETE FROM pending_logins WHERE token_hash = %s",
        [hash_token(token)],
    )


def set_up_totp(connection: Connection[DictRow], account_id: UUID, email: str) -> str | None:
    """
    Save a new secret and return the link that authenticator apps read from a QR
    code, or None if the authenticator app is already enabled.
    """
    secret = random_base32()

    result = connection.execute(
        "UPDATE accounts SET totp_secret = %s WHERE id = %s AND NOT totp_enabled",
        [
            secret,
            account_id,
        ],
    )

    if result.rowcount == 0:
        return None

    issuer = require_setting("APP_NAME")
    return TOTP(secret).provisioning_uri(name=email, issuer_name=issuer)


def enable_totp(connection: Connection[DictRow], account_id: UUID, code: str) -> bool:
    """
    Turn on the authenticator app if the code matches the secret from set up.
    """
    if not _use_totp_code(connection, account_id, code, require_enabled=False):
        return False

    connection.execute(
        "UPDATE accounts SET totp_enabled = true WHERE id = %s",
        [account_id],
    )
    return True


def check_totp_code(connection: Connection[DictRow], account_id: UUID, code: str) -> bool:
    return _use_totp_code(connection, account_id, code, require_enabled=True)


def disable_totp(connection: Connection[DictRow], account_id: UUID) -> None:
    connection.execute(
        """
        UPDATE accounts
        SET totp_secret = NULL, totp_enabled = false, totp_last_time_step = NULL
        WHERE id = %s
        """,
        [account_id],
    )


def create_recovery_codes(connection: Connection[DictRow], account_id: UUID) -> list[str]:
    """
    Replace the account's recovery codes and return the new ones. Each works once.
    """
    connection.execute("DELETE FROM recovery_codes WHERE account_id = %s", [account_id])
    codes = []

    for _ in range(RECOVERY_CODE_COUNT):
        characters = "".join(secrets.choice(RECOVERY_CODE_ALPHABET) for _ in range(16))
        groups = [characters[index : index + 4] for index in range(0, 16, 4)]
        code = "-".join(groups)
        codes.append(code)

        connection.execute(
            "INSERT INTO recovery_codes (code_hash, account_id) VALUES (%s, %s)",
            [
                _hash_recovery_code(code),
                account_id,
            ],
        )

    return codes


def create_first_recovery_codes(connection: Connection[DictRow], account_id: UUID) -> list[str]:
    """
    Return new recovery codes if the account has none, which is the case when it
    turns on its first second step. Return an empty list otherwise.
    """

    if count_recovery_codes(connection, account_id) > 0:
        return []

    return create_recovery_codes(connection, account_id)


def use_recovery_code(connection: Connection[DictRow], account_id: UUID, code: str) -> bool:
    result = connection.execute(
        "DELETE FROM recovery_codes WHERE code_hash = %s AND account_id = %s",
        [
            _hash_recovery_code(code),
            account_id,
        ],
    )
    return result.rowcount == 1


def count_recovery_codes(connection: Connection[DictRow], account_id: UUID) -> int:
    row = connection.execute(
        "SELECT count(*) AS total FROM recovery_codes WHERE account_id = %s",
        [account_id],
    ).fetchone()
    assert row is not None

    total: int = row["total"]
    return total


def delete_recovery_codes_if_off(connection: Connection[DictRow], account_id: UUID) -> None:
    """
    Delete the recovery codes once no second step is left, so they cannot turn it
    back on.
    """

    if not list_methods(connection, account_id):
        connection.execute("DELETE FROM recovery_codes WHERE account_id = %s", [account_id])


def _hash_recovery_code(code: str) -> bytes:
    # Accepts the code with or without dashes and spaces, in any case.
    characters = code.replace("-", "").replace(" ", "").lower()
    return hash_token(characters)


def _use_totp_code(
    connection: Connection[DictRow],
    account_id: UUID,
    code: str,
    require_enabled: bool,
) -> bool:
    row = connection.execute(
        "SELECT totp_secret, totp_enabled, totp_last_time_step FROM accounts WHERE id = %s",
        [account_id],
    ).fetchone()
    assert row is not None

    if row["totp_secret"] is None or row["totp_enabled"] != require_enabled:
        return False

    totp = TOTP(row["totp_secret"])
    current_time_step = totp.timecode(time.time())

    # One step either way allows for a clock that is a little off.
    for time_step in (current_time_step - 1, current_time_step, current_time_step + 1):
        expected_code = totp.generate_otp(time_step)
        is_newer = row["totp_last_time_step"] is None or time_step > row["totp_last_time_step"]

        if is_newer and hmac.compare_digest(code.encode(), expected_code.encode()):
            connection.execute(
                "UPDATE accounts SET totp_last_time_step = %s WHERE id = %s",
                [
                    time_step,
                    account_id,
                ],
            )
            return True

    return False
