import json

from encryption_library.core import Key
from encryption_library.workspaces.key_store import KeyStore


class ProtectedKeyStore:
    """
    Encrypt everything in an app's key store with the server key.

    This stops someone with a copy of the database from guessing passwords, and
    someone who can change the database from swapping in their own keys.
    """

    def __init__(self, key_store: KeyStore, server_key: Key):
        self._key_store = key_store
        self._server_key = server_key

    def save_public_key(self, member_id: str, public_key: bytes) -> None:
        context = _create_public_key_context(member_id)
        encrypted_public_key = self._server_key.encrypt(public_key, context)
        self._key_store.save_public_key(member_id, encrypted_public_key)

    def load_public_key(self, member_id: str) -> bytes:
        encrypted_public_key = self._key_store.load_public_key(member_id)
        context = _create_public_key_context(member_id)
        return self._server_key.decrypt(encrypted_public_key, context)

    def save_locked_key(self, key_id: str, holder_id: str, locked_key: bytes) -> None:
        context = _create_locked_key_context(key_id, holder_id)
        encrypted_locked_key = self._server_key.encrypt(locked_key, context)
        self._key_store.save_locked_key(key_id, holder_id, encrypted_locked_key)

    def load_locked_keys(self, key_id: str) -> dict[str, bytes]:
        encrypted_locked_keys = self._key_store.load_locked_keys(key_id)
        locked_keys = {}

        for holder_id, encrypted_locked_key in encrypted_locked_keys.items():
            context = _create_locked_key_context(key_id, holder_id)
            locked_keys[holder_id] = self._server_key.decrypt(encrypted_locked_key, context)

        return locked_keys

    def load_locked_keys_held_by(self, holder_id: str) -> dict[str, bytes]:
        encrypted_locked_keys = self._key_store.load_locked_keys_held_by(holder_id)
        locked_keys = {}

        for key_id, encrypted_locked_key in encrypted_locked_keys.items():
            context = _create_locked_key_context(key_id, holder_id)
            locked_keys[key_id] = self._server_key.decrypt(encrypted_locked_key, context)

        return locked_keys

    def delete_locked_key(self, key_id: str, holder_id: str) -> None:
        self._key_store.delete_locked_key(key_id, holder_id)


def replace_server_key(
    key_store: KeyStore,
    old_server_key: Key,
    new_server_key: Key,
    member_ids: list[str],
    key_ids: list[str],
) -> None:
    """
    Encrypt the saved keys with a new server key instead of the old one.

    Pass every member ID and key ID exactly as the key store saved them, because
    anything left out still needs the old server key. Run this in one database
    transaction.
    """
    old_key_store = ProtectedKeyStore(key_store, old_server_key)
    new_key_store = ProtectedKeyStore(key_store, new_server_key)

    for member_id in member_ids:
        public_key = old_key_store.load_public_key(member_id)
        new_key_store.save_public_key(member_id, public_key)

    for key_id in key_ids:
        locked_keys = old_key_store.load_locked_keys(key_id)

        if not locked_keys:
            raise ValueError(f"The key store has no keys saved under {key_id}.")

        for holder_id, locked_key in locked_keys.items():
            new_key_store.save_locked_key(key_id, holder_id, locked_key)


def _create_public_key_context(member_id: str) -> str:
    return f"public_key:{member_id}"


def _create_locked_key_context(key_id: str, holder_id: str) -> str:
    # JSON keeps the two IDs apart whatever characters they contain. Joining them
    # with a separator could give two different rows the same context.
    return json.dumps([key_id, holder_id])
