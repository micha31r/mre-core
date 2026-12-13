import secrets
from dataclasses import dataclass

from encryption_library.core import Key, create_key
from encryption_library.workspaces.errors import AccessDeniedError


@dataclass
class SessionToken:
    member_id: str
    session_id: str
    session_key: Key

    def to_text(self) -> str:
        parts = [
            self.member_id.encode().hex(),
            self.session_id,
            self.session_key.raw_bytes.hex(),
        ]
        return ".".join(parts)


def create_session_token(member_id: str) -> SessionToken:
    session_id = secrets.token_hex(16)
    return SessionToken(member_id, session_id, create_key())


def read_session_token(text: str) -> SessionToken:
    parts = text.split(".")

    if len(parts) != 3:
        raise AccessDeniedError("The session token is malformed.")

    try:
        member_id = bytes.fromhex(parts[0]).decode()
        session_key = Key(bytes.fromhex(parts[2]))
    except ValueError as error:
        raise AccessDeniedError("The session token is malformed.") from error

    return SessionToken(member_id, parts[1], session_key)
