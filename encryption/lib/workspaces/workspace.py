from encryption_library.core import Key, create_key
from encryption_library.workspaces.document import Document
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
        locked_key = self._key.encrypt(document_key.raw_bytes, document_key_id)
        self._key_store.save_locked_key(document_key_id, self._key_id, locked_key)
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
