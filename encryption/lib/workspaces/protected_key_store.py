import json

from encryption_library.core import Key
from encryption_library.workspaces.key_store import KeyStore


class ProtectedKeyStore:
    """Encrypt everything in an app's key store with the server key.

    The server key is kept outside the database. Without it, someone who copies
    the database cannot guess passwords, and someone who changes the database
    cannot swap in their own keys. Loading raises DecryptionError if a saved value
    was changed, was moved from another row or needs a different server key.
    """

    def __init__(self, key_store: KeyStore, server_key: Key):
        """Create a protected key store around the app's own key store.

        Apps do not call this. `create_member` and `unlock_member` do it for them.
        """
        self._key_store = key_store
        self._server_key = server_key

    def save_public_key(self, member_id: str, public_key: bytes) -> None:
        """Encrypt a member's public key and save it.

        Returns nothing. A public key is not secret, but encrypting it stops
        someone from replacing it in the database.
        """
        context = _create_public_key_context(member_id)
        encrypted_public_key = self._server_key.encrypt(public_key, context)
        self._key_store.save_public_key(member_id, encrypted_public_key)

    def load_public_key(self, member_id: str) -> bytes:
        """Load a member's public key, decrypt it and return it.

        If the member does not exist, the app's own error is passed on.
        """
        encrypted_public_key = self._key_store.load_public_key(member_id)
        context = _create_public_key_context(member_id)
        return self._server_key.decrypt(encrypted_public_key, context)

    def save_locked_key(self, key_id: str, holder_id: str, locked_key: bytes) -> None:
        """Encrypt one holder's locked copy of a key and save it.

        Returns nothing. Replaces the same holder's earlier copy, if any.
        """
        context = _create_locked_key_context(key_id, holder_id)
        encrypted_locked_key = self._server_key.encrypt(locked_key, context)
        self._key_store.save_locked_key(key_id, holder_id, encrypted_locked_key)

    def load_locked_keys(self, key_id: str) -> dict[str, bytes]:
        """Load and decrypt every locked copy of one key.

        Returns the copies by holder ID, or an empty dict if there are none.
        """
        encrypted_locked_keys = self._key_store.load_locked_keys(key_id)
        locked_keys = {}

        for holder_id, encrypted_locked_key in encrypted_locked_keys.items():
            context = _create_locked_key_context(key_id, holder_id)
            locked_keys[holder_id] = self._server_key.decrypt(encrypted_locked_key, context)

        return locked_keys

    def load_locked_keys_held_by(self, holder_id: str) -> dict[str, bytes]:
        """Load and decrypt every locked key that one holder can open.

        Returns the copies by key ID, or an empty dict if there are none.
        """
        encrypted_locked_keys = self._key_store.load_locked_keys_held_by(holder_id)
        locked_keys = {}

        for key_id, encrypted_locked_key in encrypted_locked_keys.items():
            context = _create_locked_key_context(key_id, holder_id)
            locked_keys[key_id] = self._server_key.decrypt(encrypted_locked_key, context)

        return locked_keys

    def delete_locked_key(self, key_id: str, holder_id: str) -> None:
        """Delete one holder's locked copy of a key.

        Returns nothing. Does nothing if that copy does not exist.
        """
        self._key_store.delete_locked_key(key_id, holder_id)


def replace_server_key(
    key_store: KeyStore,
    old_server_key: Key,
    new_server_key: Key,
    member_ids: list[str],
    key_ids: list[str],
) -> None:
    """Encrypt the saved keys with a new server key instead of the old one.

    Returns nothing. Pass every member ID and key ID in the app's key store,
    because anything left out still needs the old server key. Run this in one
    database transaction, so a failure cannot leave some keys on each server key.
    Raises DecryptionError if the old server key is wrong.
    """
    old_key_store = ProtectedKeyStore(key_store, old_server_key)
    new_key_store = ProtectedKeyStore(key_store, new_server_key)

    for member_id in member_ids:
        public_key = old_key_store.load_public_key(member_id)
        new_key_store.save_public_key(member_id, public_key)

    for key_id in key_ids:
        locked_keys = old_key_store.load_locked_keys(key_id)

        for holder_id, locked_key in locked_keys.items():
            new_key_store.save_locked_key(key_id, holder_id, locked_key)


def _create_public_key_context(member_id: str) -> str:
    """Create the context that ties a public key to its member.

    Returns text that is different for every member.
    """
    return f"public_key:{member_id}"


def _create_locked_key_context(key_id: str, holder_id: str) -> str:
    """Create the context that ties a locked key to its row in the key store.

    Returns text that is different for every pair of IDs.
    """

    # JSON keeps the two IDs apart whatever characters they contain. Joining them
    # with a separator could give two different rows the same context.
    return json.dumps([key_id, holder_id])
