from typing import Protocol

from encryption_library.core import Key, share_key
from encryption_library.workspaces.errors import AlreadyExistsError


# Key IDs and holder IDs start with their kind, so a member and a workspace with
# the same ID cannot be mixed up.
MEMBER_PREFIX = "member:"
WORKSPACE_PREFIX = "workspace:"
DOCUMENT_PREFIX = "document:"


class KeyStore(Protocol):
    """Save and load keys in the app's own database.

    Each app writes its own version of this class. Everything it receives is
    already encrypted with the server key, so it is safe to store. `key_id` says
    which key is locked, and `holder_id` says who can open that copy.
    """

    def save_public_key(self, member_id: str, public_key: bytes) -> None:
        """Save a member's public key.

        Returns nothing. Replaces the member's earlier public key, if any.
        """

    def load_public_key(self, member_id: str) -> bytes:
        """Load a member's public key and return it.

        Raise an error of the app's choice if the member does not exist. Sharing
        with an unknown member passes that error on.
        """

    def save_locked_key(self, key_id: str, holder_id: str, locked_key: bytes) -> None:
        """Save one holder's locked copy of a key.

        Returns nothing. Replaces the same holder's earlier copy, if any.
        """

    def load_locked_keys(self, key_id: str) -> dict[str, bytes]:
        """Load every locked copy of one key and return them by holder ID.

        Returns an empty dict if there are none.
        """

    def load_locked_keys_held_by(self, holder_id: str) -> dict[str, bytes]:
        """Load every locked key that one holder can open and return them by key ID.

        Returns an empty dict if there are none.
        """

    def delete_locked_key(self, key_id: str, holder_id: str) -> None:
        """Delete one holder's locked copy of a key.

        Returns nothing. Does nothing if that copy does not exist.
        """


def check_id_is_unused(key_store: KeyStore, key_id: str) -> None:
    """Check that no key is saved under an ID yet.

    Returns nothing. Raises AlreadyExistsError if the ID has locked keys.
    """
    if key_store.load_locked_keys(key_id):
        raise AlreadyExistsError(f"{key_id} already exists.")


def share_with_member(key_store: KeyStore, key_id: str, key: Key, member_id: str) -> None:
    """Lock a copy of a key for a member and save it.

    Returns nothing. Sharing again with the same member replaces their copy. If
    the member does not exist, the key store's own error is passed on.
    """
    member_public_key = key_store.load_public_key(member_id)
    locked_key = share_key(key, member_public_key)
    holder_id = MEMBER_PREFIX + member_id
    key_store.save_locked_key(key_id, holder_id, locked_key)
