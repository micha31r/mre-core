from encryption_library.core import Key
from encryption_library.workspaces.key_store import (
    DOCUMENT_PREFIX,
    MEMBER_PREFIX,
    KeyStore,
    share_with_member,
)


class Document:
    def __init__(self, key_store: KeyStore, document_id: str, key: Key):
        self._key_store = key_store
        self._key_id = DOCUMENT_PREFIX + document_id
        self._key = key

    def encrypt(self, data: bytes) -> bytes:
        return self._key.encrypt(data, self._key_id)

    def decrypt(self, encrypted_data: bytes) -> bytes:
        return self._key.decrypt(encrypted_data, self._key_id)

    def share(self, member_id: str) -> None:
        share_with_member(self._key_store, self._key_id, self._key, member_id)

    def revoke(self, member_id: str) -> None:
        """
        Delete the member's own copy of the document key.

        A member who has the workspace can still open the document.
        """
        self._key_store.delete_locked_key(self._key_id, MEMBER_PREFIX + member_id)
