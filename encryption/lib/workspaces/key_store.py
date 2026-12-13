from typing import Protocol

from encryption_library.core import Key, share_key
from encryption_library.workspaces.errors import AlreadyExistsError


# Key IDs and holder IDs start with their kind, which keeps a member and a
# workspace with the same ID apart.
MEMBER_PREFIX = "member:"
WORKSPACE_PREFIX = "workspace:"
DOCUMENT_PREFIX = "document:"


class KeyStore(Protocol):
    """
    Save and load keys in the app's own database. Each app writes its own version.

    `key_id` says which key is locked, and `holder_id` says who can open that copy.
    Saving replaces any value with the same IDs. `load_public_key` must raise an
    error for an unknown member.
    """

    def save_public_key(self, member_id: str, public_key: bytes) -> None:
        ...

    def load_public_key(self, member_id: str) -> bytes:
        ...

    def save_locked_key(self, key_id: str, holder_id: str, locked_key: bytes) -> None:
        ...

    # Returns every locked copy of one key, by holder ID.
    def load_locked_keys(self, key_id: str) -> dict[str, bytes]:
        ...

    # Returns every locked key that one holder can open, by key ID.
    def load_locked_keys_held_by(self, holder_id: str) -> dict[str, bytes]:
        ...

    def delete_locked_key(self, key_id: str, holder_id: str) -> None:
        ...


def check_id_is_unused(key_store: KeyStore, key_id: str) -> None:
    if key_store.load_locked_keys(key_id):
        raise AlreadyExistsError(f"{key_id} already exists.")


def share_with_member(key_store: KeyStore, key_id: str, key: Key, member_id: str) -> None:
    member_public_key = key_store.load_public_key(member_id)
    locked_key = share_key(key, member_public_key)
    holder_id = MEMBER_PREFIX + member_id
    key_store.save_locked_key(key_id, holder_id, locked_key)
