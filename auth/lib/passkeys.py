import json
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

from psycopg import Connection
from psycopg.rows import DictRow
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers import parse_authentication_credential_json
from webauthn.helpers.exceptions import WebAuthnException
from webauthn.helpers.structs import PublicKeyCredentialDescriptor

from auth_library.settings import require_setting


CHALLENGE_LIFETIME = timedelta(minutes=5)


@dataclass
class Passkey:
    id: UUID
    name: str


def start_registration(
    connection: Connection[DictRow],
    account_id: UUID,
    email: str,
) -> dict[str, Any]:
    """
    Return the options that the browser passes to navigator.credentials.create.
    """
    options = generate_registration_options(
        rp_id=require_setting("PASSKEY_RP_ID"),
        rp_name=require_setting("APP_NAME"),
        user_id=account_id.bytes,
        user_name=email,
        exclude_credentials=_list_descriptors(connection, account_id),
    )

    connection.execute(
        """
        INSERT INTO passkey_registrations (account_id, challenge, expires_at)
        VALUES (%s, %s, now() + %s)
        ON CONFLICT (account_id)
        DO UPDATE SET challenge = excluded.challenge, expires_at = excluded.expires_at
        """,
        [
            account_id,
            options.challenge,
            CHALLENGE_LIFETIME,
        ],
    )
    options_json: dict[str, Any] = json.loads(options_to_json(options))
    return options_json


def finish_registration(
    connection: Connection[DictRow],
    account_id: UUID,
    name: str,
    credential: dict[str, Any],
) -> UUID | None:
    """
    Save the passkey that the browser created and return its ID, or None if the
    response does not match the started registration.
    """
    row = connection.execute(
        """
        DELETE FROM passkey_registrations
        WHERE account_id = %s AND expires_at > now()
        RETURNING challenge
        """,
        [account_id],
    ).fetchone()

    if row is None:
        return None

    try:
        verified = verify_registration_response(
            credential=credential,
            expected_challenge=row["challenge"],
            expected_rp_id=require_setting("PASSKEY_RP_ID"),
            expected_origin=require_setting("PASSKEY_ORIGIN"),
        )
    except WebAuthnException:
        return None

    passkey_id = uuid4()

    connection.execute(
        """
        INSERT INTO passkeys (id, account_id, name, credential_id, public_key, sign_count)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (credential_id) DO NOTHING
        """,
        [
            passkey_id,
            account_id,
            name,
            verified.credential_id,
            verified.credential_public_key,
            verified.sign_count,
        ],
    )
    return passkey_id


def start_authentication(
    connection: Connection[DictRow],
    account_id: UUID,
) -> tuple[dict[str, Any], bytes]:
    """
    Return the options that the browser passes to navigator.credentials.get, and
    the challenge to save until the response comes back.
    """
    options = generate_authentication_options(
        rp_id=require_setting("PASSKEY_RP_ID"),
        allow_credentials=_list_descriptors(connection, account_id),
    )
    options_json: dict[str, Any] = json.loads(options_to_json(options))
    return options_json, options.challenge


def finish_authentication(
    connection: Connection[DictRow],
    account_id: UUID,
    challenge: bytes,
    credential: dict[str, Any],
) -> bool:
    """
    Check that one of the account's passkeys signed the challenge.
    """
    try:
        credential_id = parse_authentication_credential_json(credential).raw_id
    except WebAuthnException:
        return False

    passkey = connection.execute(
        """
        SELECT id, public_key, sign_count
        FROM passkeys
        WHERE account_id = %s AND credential_id = %s
        """,
        [
            account_id,
            credential_id,
        ],
    ).fetchone()

    if passkey is None:
        return False

    try:
        verified = verify_authentication_response(
            credential=credential,
            expected_challenge=challenge,
            expected_rp_id=require_setting("PASSKEY_RP_ID"),
            expected_origin=require_setting("PASSKEY_ORIGIN"),
            credential_public_key=passkey["public_key"],
            credential_current_sign_count=passkey["sign_count"],
        )
    except WebAuthnException:
        return False

    connection.execute(
        "UPDATE passkeys SET sign_count = %s WHERE id = %s",
        [
            verified.new_sign_count,
            passkey["id"],
        ],
    )
    return True


def list_passkeys(connection: Connection[DictRow], account_id: UUID) -> list[Passkey]:
    rows = connection.execute(
        "SELECT id, name FROM passkeys WHERE account_id = %s ORDER BY name, id",
        [account_id],
    )
    return [Passkey(row["id"], row["name"]) for row in rows]


def delete_passkey(connection: Connection[DictRow], account_id: UUID, passkey_id: UUID) -> bool:
    result = connection.execute(
        "DELETE FROM passkeys WHERE id = %s AND account_id = %s",
        [
            passkey_id,
            account_id,
        ],
    )
    return result.rowcount == 1


def _list_descriptors(
    connection: Connection[DictRow],
    account_id: UUID,
) -> list[PublicKeyCredentialDescriptor]:
    rows = connection.execute(
        "SELECT credential_id FROM passkeys WHERE account_id = %s",
        [account_id],
    )
    return [PublicKeyCredentialDescriptor(id=row["credential_id"]) for row in rows]
