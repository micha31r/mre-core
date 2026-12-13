from encryption_library.core import Key
from encryption_library.workspaces.key_store import (
    DOCUMENT_PREFIX,
    MEMBER_PREFIX,
    KeyStore,
    share_with_member,
)


class Document:
    """Encrypt, decrypt and share one document that a member has opened.

    Returned by `Workspace.create_document` and `Member.open_document`.
    """

    def __init__(self, key_store: KeyStore, document_id: str, key: Key):
        """Create a document from its ID and its opened key.

        Apps do not call this. They create or open documents instead.
        """
        self._key_store = key_store
        self._key_id = DOCUMENT_PREFIX + document_id
        self._key = key

    def encrypt(self, data: bytes) -> bytes:
        """Encrypt the document's data and return bytes that are safe to store.

        The result can only be decrypted as this same document.
        """
        return self._key.encrypt(data, self._key_id)

    def decrypt(self, encrypted_data: bytes) -> bytes:
        """Decrypt the result of `encrypt` and return the original data.

        Raises DecryptionError if the data belongs to another document or was
        changed.
        """
        return self._key.decrypt(encrypted_data, self._key_id)

    def share(self, member_id: str) -> None:
        """Let a member open this document, but nothing else in the workspace.

        Returns nothing. If the member does not exist, the key store's own error
        is passed on.
        """
        share_with_member(self._key_store, self._key_id, self._key, member_id)

    def revoke(self, member_id: str) -> None:
        """Delete the member's own copy of the document key.

        Returns nothing. A member who has the workspace can still open the
        document.
        """
        self._key_store.delete_locked_key(self._key_id, MEMBER_PREFIX + member_id)
