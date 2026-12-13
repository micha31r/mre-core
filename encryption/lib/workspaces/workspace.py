from encryption_library.core import Key, create_key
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


class Workspace:
    """Share one workspace that a member has opened, and create documents in it.

    Returned by `Member.create_workspace` and `Member.open_workspace`.
    """

    def __init__(self, key_store: KeyStore, workspace_id: str, key: Key):
        """Create a workspace from its ID and its opened key.

        Apps do not call this. They create or open workspaces instead.
        """
        self._key_store = key_store
        self._key_id = WORKSPACE_PREFIX + workspace_id
        self._key = key

    def create_document(self, document_id: str) -> Document:
        """Create a document that everyone in the workspace can open.

        Returns the opened document. Raises AlreadyExistsError if the document
        ID is already used, even by another workspace.
        """
        document_key_id = DOCUMENT_PREFIX + document_id
        check_id_is_unused(self._key_store, document_key_id)

        document_key = create_key()
        self._save_document_key(document_key_id, document_key)
        return Document(self._key_store, document_id, document_key)

    def share(self, member_id: str) -> None:
        """Let a member open this workspace and every document in it.

        Returns nothing. If the member does not exist, the key store's own error
        is passed on.
        """
        share_with_member(self._key_store, self._key_id, self._key, member_id)

    def revoke(self, member_id: str) -> None:
        """Delete the member's copy of the workspace key.

        Returns nothing. Documents shared with the member one at a time stay
        shared.
        """
        self._key_store.delete_locked_key(self._key_id, MEMBER_PREFIX + member_id)

    def replace_key(self) -> None:
        """Replace the workspace key with a new one, for example after a leak.

        Returns nothing. Members keep their access, and documents do not need to
        be encrypted again. Run this in one database transaction, so a failure
        cannot leave keys half replaced. If the leaked key may have been used to
        open document keys, also call `replace_document_key` for each document.
        """
        new_key = create_key()
        locked_document_keys = self._key_store.load_locked_keys_held_by(self._key_id)

        for document_key_id, locked_key in locked_document_keys.items():
            raw_bytes = self._key.decrypt(locked_key, document_key_id)
            new_locked_key = new_key.encrypt(raw_bytes, document_key_id)
            self._key_store.save_locked_key(document_key_id, self._key_id, new_locked_key)

        for holder_id in self._key_store.load_locked_keys(self._key_id):
            member_id = holder_id.removeprefix(MEMBER_PREFIX)
            share_with_member(self._key_store, self._key_id, new_key, member_id)

        self._key = new_key

    def replace_document_key(self, document_id: str, encrypted_items: list[bytes]) -> list[bytes]:
        """Replace a document's key and encrypt its data again with the new one.

        Pass everything that was encrypted with this document, because the old key
        is gone afterwards. Returns the new encrypted items in the same order. Save
        them in the same database transaction as this call, or the document cannot
        be opened. Everyone who can open the document keeps their access.

        Raises AccessDeniedError if the workspace does not hold the document, and
        DecryptionError if an item does not belong to it. Nothing is saved then.
        """
        document_key_id = DOCUMENT_PREFIX + document_id
        locked_keys = self._key_store.load_locked_keys(document_key_id)
        locked_key = locked_keys.get(self._key_id)

        if locked_key is None:
            raise AccessDeniedError(f"The workspace does not hold document {document_id}.")

        old_raw_bytes = self._key.decrypt(locked_key, document_key_id)
        old_document = Document(self._key_store, document_id, Key(old_raw_bytes))
        new_key = create_key()
        new_document = Document(self._key_store, document_id, new_key)
        new_encrypted_items = []

        for encrypted_item in encrypted_items:
            data = old_document.decrypt(encrypted_item)
            new_encrypted_item = new_document.encrypt(data)
            new_encrypted_items.append(new_encrypted_item)

        self._save_document_key(document_key_id, new_key)

        # Members who were given only this document need a copy of the new key too.
        for holder_id in locked_keys:
            if holder_id.startswith(MEMBER_PREFIX):
                member_id = holder_id.removeprefix(MEMBER_PREFIX)
                new_document.share(member_id)

        return new_encrypted_items

    def _save_document_key(self, document_key_id: str, document_key: Key) -> None:
        """Lock a document key with the workspace key and save it.

        Returns nothing. Replaces the workspace's earlier copy, if any.
        """
        locked_key = self._key.encrypt(document_key.raw_bytes, document_key_id)
        self._key_store.save_locked_key(document_key_id, self._key_id, locked_key)
