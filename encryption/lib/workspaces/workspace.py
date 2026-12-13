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
    def __init__(self, key_store: KeyStore, workspace_id: str, key: Key):
        self._key_store = key_store
        self._key_id = WORKSPACE_PREFIX + workspace_id
        self._key = key

    def create_document(self, document_id: str) -> Document:
        document_key_id = DOCUMENT_PREFIX + document_id
        check_id_is_unused(self._key_store, document_key_id)

        document_key = create_key()
        self._save_document_key(document_key_id, document_key)
        return Document(self._key_store, document_id, document_key)

    def share(self, member_id: str) -> None:
        share_with_member(self._key_store, self._key_id, self._key, member_id)

    def revoke(self, member_id: str) -> None:
        """
        Delete the member's copy of the workspace key.

        Keep at least one member, because their copies are the only copies of the
        key. Documents shared with the member one at a time stay shared.
        """
        self._key_store.delete_locked_key(self._key_id, MEMBER_PREFIX + member_id)

    def replace_key(self) -> None:
        """
        Replace the workspace key after a leak, keeping everyone's access.

        Run this in one database transaction, or a failure can lose keys. Document
        keys stay the same, so replace those too if they may have leaked.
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
        """
        Replace a document's key and return its data encrypted with the new one.

        Pass everything encrypted with this document, because the old key is gone
        afterwards. Save the result in the same database transaction as this call.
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
        locked_key = self._key.encrypt(document_key.raw_bytes, document_key_id)
        self._key_store.save_locked_key(document_key_id, self._key_id, locked_key)
