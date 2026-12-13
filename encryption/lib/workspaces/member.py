import time
from datetime import timedelta

from encryption_library.core import (
    DecryptionError,
    Key,
    KeyPair,
    create_key,
    create_key_pair,
    lock_private_key,
    open_shared_key,
    share_key,
    unlock_private_key,
)
from encryption_library.workspaces.document import Document
from encryption_library.workspaces.errors import AccessDeniedError
from encryption_library.workspaces.key_store import (
    DOCUMENT_PREFIX,
    MEMBER_PREFIX,
    WORKSPACE_PREFIX,
    KeyStore,
    check_id_is_unused,
    share_with_member,
)
from encryption_library.workspaces.protected_key_store import ProtectedKeyStore
from encryption_library.workspaces.session_token import create_session_token, read_session_token
from encryption_library.workspaces.workspace import Workspace


# A member's private key is held by their password and by each of their sessions.
PASSWORD_HOLDER_ID = "password"
SESSION_PREFIX = "session:"

# A session is saved as its expiry time, then the private key.
EXPIRY_LENGTH = 8


class Member:
    def __init__(self, key_store: KeyStore, member_id: str, key_pair: KeyPair):
        self._key_store = key_store
        self.member_id = member_id
        self._holder_id = MEMBER_PREFIX + member_id
        self._key_pair = key_pair

    def create_workspace(self, workspace_id: str) -> Workspace:
        workspace_key_id = WORKSPACE_PREFIX + workspace_id
        check_id_is_unused(self._key_store, workspace_key_id)

        workspace_key = create_key()

        # The saved public key stays correct if another session replaced the key pair.
        share_with_member(self._key_store, workspace_key_id, workspace_key, self.member_id)
        return Workspace(self._key_store, workspace_id, workspace_key)

    def open_workspace(self, workspace_id: str) -> Workspace:
        locked_keys = self._key_store.load_locked_keys(WORKSPACE_PREFIX + workspace_id)
        workspace_key = self._open_own_copy(locked_keys)

        if workspace_key is None:
            raise AccessDeniedError(f"The member cannot open workspace {workspace_id}.")

        return Workspace(self._key_store, workspace_id, workspace_key)

    def open_document(self, document_id: str) -> Document:
        document_key_id = DOCUMENT_PREFIX + document_id
        locked_keys = self._key_store.load_locked_keys(document_key_id)
        document_key = self._open_own_copy(locked_keys)

        if document_key is None:
            document_key = self._open_workspace_copy(document_key_id, locked_keys)

        if document_key is None:
            raise AccessDeniedError(f"The member cannot open document {document_id}.")

        return Document(self._key_store, document_id, document_key)

    def replace_key_pair(self, password: str) -> None:
        """
        Replace the member's key pair after a leak or to change their password.

        This ends all of the member's sessions. Run it in one database transaction,
        or a failure can lose keys.
        """
        new_key_pair = create_key_pair()
        locked_keys = self._key_store.load_locked_keys_held_by(self._holder_id)

        for key_id, locked_key in locked_keys.items():
            key = open_shared_key(locked_key, self._key_pair)
            new_locked_key = share_key(key, new_key_pair.public_key)
            self._key_store.save_locked_key(key_id, self._holder_id, new_locked_key)

        _save_key_pair(self._key_store, self.member_id, new_key_pair, password)
        self._key_pair = new_key_pair

    def start_session(self, valid_for: timedelta) -> str:
        """
        Keep the member logged in across requests and return a token for their cookie.

        Anyone with the token can act as the member until it expires, so protect it
        like a password.
        """
        token = create_session_token(self.member_id)
        session_holder_id = SESSION_PREFIX + token.session_id

        expires_at = int(time.time() + valid_for.total_seconds())
        session_data = expires_at.to_bytes(EXPIRY_LENGTH, "big") + self._key_pair.private_key
        locked_session = token.session_key.encrypt(session_data, session_holder_id)

        member_key_id = MEMBER_PREFIX + self.member_id
        self._key_store.save_locked_key(member_key_id, session_holder_id, locked_session)
        return token.to_text()

    def _open_own_copy(self, locked_keys: dict[str, bytes]) -> Key | None:
        locked_key = locked_keys.get(self._holder_id)

        if locked_key is None:
            return None

        return open_shared_key(locked_key, self._key_pair)

    def _open_workspace_copy(
        self, document_key_id: str, locked_keys: dict[str, bytes]
    ) -> Key | None:
        for holder_id, locked_key in locked_keys.items():
            if not holder_id.startswith(WORKSPACE_PREFIX):
                continue

            # A workspace's holder ID is also the ID of its key.
            locked_workspace_keys = self._key_store.load_locked_keys(holder_id)
            workspace_key = self._open_own_copy(locked_workspace_keys)

            # Another workspace may hold the document too, so keep looking.
            if workspace_key is None:
                continue

            raw_bytes = workspace_key.decrypt(locked_key, document_key_id)
            return Key(raw_bytes)

        return None


def create_member(key_store: KeyStore, server_key: Key, member_id: str, password: str) -> Member:
    protected_key_store = ProtectedKeyStore(key_store, server_key)
    check_id_is_unused(protected_key_store, MEMBER_PREFIX + member_id)

    key_pair = create_key_pair()
    _save_key_pair(protected_key_store, member_id, key_pair, password)
    return Member(protected_key_store, member_id, key_pair)


def unlock_member(key_store: KeyStore, server_key: Key, member_id: str, password: str) -> Member:
    protected_key_store = ProtectedKeyStore(key_store, server_key)
    locked_keys = protected_key_store.load_locked_keys(MEMBER_PREFIX + member_id)
    locked_private_key = locked_keys.get(PASSWORD_HOLDER_ID)

    if locked_private_key is None:
        raise AccessDeniedError(f"There is no member {member_id}.")

    key_pair = unlock_private_key(locked_private_key, password)
    return Member(protected_key_store, member_id, key_pair)


def open_session(key_store: KeyStore, server_key: Key, token_text: str) -> Member:
    token = read_session_token(token_text)
    protected_key_store = ProtectedKeyStore(key_store, server_key)
    session_holder_id = SESSION_PREFIX + token.session_id

    locked_keys = protected_key_store.load_locked_keys(MEMBER_PREFIX + token.member_id)
    locked_session = locked_keys.get(session_holder_id)

    if locked_session is None:
        raise AccessDeniedError("The session has ended.")

    try:
        session_data = token.session_key.decrypt(locked_session, session_holder_id)
    except DecryptionError as error:
        raise AccessDeniedError("The session token is wrong.") from error

    expires_at = int.from_bytes(session_data[:EXPIRY_LENGTH], "big")

    if time.time() >= expires_at:
        raise AccessDeniedError("The session has expired.")

    key_pair = KeyPair(session_data[EXPIRY_LENGTH:])

    # Replacing the key pair ends every session that started with the old one.
    if key_pair.public_key != protected_key_store.load_public_key(token.member_id):
        raise AccessDeniedError("The session started before the key pair was replaced.")

    return Member(protected_key_store, token.member_id, key_pair)


def end_session(key_store: KeyStore, token_text: str) -> None:
    token = read_session_token(token_text)
    member_key_id = MEMBER_PREFIX + token.member_id
    key_store.delete_locked_key(member_key_id, SESSION_PREFIX + token.session_id)


def _save_key_pair(key_store: KeyStore, member_id: str, key_pair: KeyPair, password: str) -> None:
    locked_private_key = lock_private_key(key_pair, password)
    member_key_id = MEMBER_PREFIX + member_id
    key_store.save_public_key(member_id, key_pair.public_key)
    key_store.save_locked_key(member_key_id, PASSWORD_HOLDER_ID, locked_private_key)
