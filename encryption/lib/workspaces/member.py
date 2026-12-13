from encryption_library.core import (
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
)
from encryption_library.workspaces.protected_key_store import ProtectedKeyStore
from encryption_library.workspaces.workspace import Workspace


# A member's private key is opened by their password, not by another key.
PASSWORD_HOLDER_ID = "password"


class Member:
    """Create and open workspaces and documents as one logged-in user.

    Returned by `create_member` and `unlock_member`. It keeps the user's unlocked
    private key in memory.
    """

    def __init__(self, key_store: KeyStore, member_id: str, key_pair: KeyPair):
        """Create a member from their ID and their unlocked key pair.

        Apps do not call this. They create or unlock members instead.
        """
        self._key_store = key_store
        self._member_id = member_id
        self._holder_id = MEMBER_PREFIX + member_id
        self._key_pair = key_pair

    def create_workspace(self, workspace_id: str) -> Workspace:
        """Create a workspace that only this member can open.

        Returns the opened workspace. Raises AlreadyExistsError if the workspace
        ID is already used.
        """
        workspace_key_id = WORKSPACE_PREFIX + workspace_id
        check_id_is_unused(self._key_store, workspace_key_id)

        workspace_key = create_key()
        locked_key = share_key(workspace_key, self._key_pair.public_key)
        self._key_store.save_locked_key(workspace_key_id, self._holder_id, locked_key)
        return Workspace(self._key_store, workspace_id, workspace_key)

    def open_workspace(self, workspace_id: str) -> Workspace:
        """Open a workspace that is shared with this member and return it.

        Raises AccessDeniedError if it is not shared with them or does not exist.
        """
        locked_keys = self._key_store.load_locked_keys(WORKSPACE_PREFIX + workspace_id)
        workspace_key = self._open_own_copy(locked_keys)

        if workspace_key is None:
            raise AccessDeniedError(f"The member cannot open workspace {workspace_id}.")

        return Workspace(self._key_store, workspace_id, workspace_key)

    def open_document(self, document_id: str) -> Document:
        """Open a document and return it.

        Works if the document itself is shared with this member, or if they can
        open a workspace that holds it. Raises AccessDeniedError if neither is
        true or the document does not exist.
        """
        document_key_id = DOCUMENT_PREFIX + document_id
        locked_keys = self._key_store.load_locked_keys(document_key_id)
        document_key = self._open_own_copy(locked_keys)

        if document_key is None:
            document_key = self._open_workspace_copy(document_key_id, locked_keys)

        if document_key is None:
            raise AccessDeniedError(f"The member cannot open document {document_id}.")

        return Document(self._key_store, document_id, document_key)

    def replace_key_pair(self, password: str) -> None:
        """Replace the member's key pair and lock the new one with a password.

        Use this when the private key or password may have leaked, and also for a
        normal password change. The password can be new or the current one.
        Returns nothing. The member keeps access to everything. Run this in one
        database transaction, so a failure cannot leave keys half replaced.
        """
        new_key_pair = create_key_pair()
        locked_keys = self._key_store.load_locked_keys_held_by(self._holder_id)

        for key_id, locked_key in locked_keys.items():
            key = open_shared_key(locked_key, self._key_pair)
            new_locked_key = share_key(key, new_key_pair.public_key)
            self._key_store.save_locked_key(key_id, self._holder_id, new_locked_key)

        _save_key_pair(self._key_store, self._member_id, new_key_pair, password)
        self._key_pair = new_key_pair

    def _open_own_copy(self, locked_keys: dict[str, bytes]) -> Key | None:
        """Open the copy of a key that was locked for this member.

        Returns the key, or None if there is no copy for this member.
        """
        locked_key = locked_keys.get(self._holder_id)

        if locked_key is None:
            return None

        return open_shared_key(locked_key, self._key_pair)

    def _open_workspace_copy(
        self, document_key_id: str, locked_keys: dict[str, bytes]
    ) -> Key | None:
        """Open a copy of a document key that was locked for a workspace.

        Returns the key, or None if this member cannot open any of the
        workspaces that hold the document.
        """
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
    """Create a member with a new key pair, locked with their password.

    Returns the logged-in member. Raises AlreadyExistsError if the member ID is
    already used.
    """
    protected_key_store = ProtectedKeyStore(key_store, server_key)
    check_id_is_unused(protected_key_store, MEMBER_PREFIX + member_id)

    key_pair = create_key_pair()
    _save_key_pair(protected_key_store, member_id, key_pair, password)
    return Member(protected_key_store, member_id, key_pair)


def unlock_member(key_store: KeyStore, server_key: Key, member_id: str, password: str) -> Member:
    """Unlock a member's private key with their password.

    Returns the logged-in member. Raises AccessDeniedError if the member does not
    exist, and DecryptionError if the password or server key is wrong.
    """
    protected_key_store = ProtectedKeyStore(key_store, server_key)
    locked_keys = protected_key_store.load_locked_keys(MEMBER_PREFIX + member_id)
    locked_private_key = locked_keys.get(PASSWORD_HOLDER_ID)

    if locked_private_key is None:
        raise AccessDeniedError(f"There is no member {member_id}.")

    key_pair = unlock_private_key(locked_private_key, password)
    return Member(protected_key_store, member_id, key_pair)


def _save_key_pair(key_store: KeyStore, member_id: str, key_pair: KeyPair, password: str) -> None:
    """Save a member's public key, and their private key locked with a password.

    Returns nothing. Replaces the member's earlier key pair, if any.
    """
    locked_private_key = lock_private_key(key_pair, password)
    member_key_id = MEMBER_PREFIX + member_id
    key_store.save_public_key(member_id, key_pair.public_key)
    key_store.save_locked_key(member_key_id, PASSWORD_HOLDER_ID, locked_private_key)
