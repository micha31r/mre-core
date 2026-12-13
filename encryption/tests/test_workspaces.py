from datetime import timedelta

import pytest

from encryption_library.core import DecryptionError, create_key
from encryption_library.workspaces import (
    AccessDeniedError,
    AlreadyExistsError,
    create_member,
    end_session,
    open_session,
    replace_server_key,
    unlock_member,
)


pytestmark = pytest.mark.usefixtures("fast_passwords")


class SharedNotes:
    """
    Set up a document that Bob opens through the workspace and Carol opens alone.
    """

    def __init__(self, key_store):
        self.key_store = key_store
        self.server_key = create_key()

        for member_id in ("alice", "bob", "carol", "dave"):
            create_member(key_store, self.server_key, member_id, "password")

        self.workspace = self.log_in("alice").create_workspace("notes")
        document = self.workspace.create_document("plan")
        self.encrypted_data = document.encrypt(b"secret plan")
        self.workspace.share("bob")
        document.share("carol")

    def log_in(self, member_id, password="password"):
        return unlock_member(self.key_store, self.server_key, member_id, password)

    def read(self, member_id, password="password"):
        document = self.log_in(member_id, password).open_document("plan")
        return document.decrypt(self.encrypted_data)


@pytest.fixture
def notes(key_store):
    return SharedNotes(key_store)


def test_sharing_gives_access_and_revoking_removes_it(notes):
    assert notes.read("bob") == b"secret plan"
    assert notes.read("carol") == b"secret plan"

    with pytest.raises(AccessDeniedError):
        notes.log_in("carol").open_workspace("notes")

    with pytest.raises(AccessDeniedError):
        notes.read("dave")

    notes.workspace.revoke("bob")

    with pytest.raises(AccessDeniedError):
        notes.read("bob")


def test_replacing_a_key_pair_changes_the_password_and_keeps_access(notes):
    other_session = notes.log_in("bob")
    notes.log_in("bob").replace_key_pair("new password")

    assert notes.read("bob", "new password") == b"secret plan"

    with pytest.raises(DecryptionError):
        notes.read("bob", "password")

    # A workspace created in a session from before the change must still open.
    other_session.create_workspace("ideas")
    notes.log_in("bob", "new password").open_workspace("ideas")


def test_replacing_workspace_and_document_keys_keeps_access(notes):
    old_encrypted_data = notes.encrypted_data
    workspace_with_old_key = notes.log_in("alice").open_workspace("notes")
    notes.workspace.revoke("bob")
    notes.workspace.replace_key()

    with pytest.raises(DecryptionError):
        workspace_with_old_key.replace_document_key("plan", [old_encrypted_data])

    new_encrypted_items = notes.workspace.replace_document_key("plan", [old_encrypted_data])
    notes.encrypted_data = new_encrypted_items[0]

    assert notes.read("alice") == b"secret plan"
    assert notes.read("carol") == b"secret plan"

    with pytest.raises(AccessDeniedError):
        notes.read("bob")

    with pytest.raises(DecryptionError):
        notes.log_in("alice").open_document("plan").decrypt(old_encrypted_data)


def test_replacing_the_server_key_keeps_access(notes):
    old_server_key = notes.server_key
    new_server_key = create_key()
    member_ids = list(notes.key_store.public_keys)
    key_ids = {key_id for key_id, holder_id in notes.key_store.locked_keys}

    replace_server_key(notes.key_store, old_server_key, new_server_key, member_ids, list(key_ids))

    with pytest.raises(DecryptionError):
        notes.read("bob")

    notes.server_key = new_server_key
    assert notes.read("bob") == b"secret plan"


def test_replacing_the_server_key_rejects_an_unknown_key_id(notes):
    with pytest.raises(ValueError):
        replace_server_key(notes.key_store, notes.server_key, create_key(), [], ["alice"])


def test_changed_database_rows_are_rejected(notes):
    locked_keys = notes.key_store.locked_keys
    public_keys = notes.key_store.public_keys

    # Make Bob open the notes workspace with the key of another workspace.
    notes.log_in("bob").create_workspace("ideas")
    locked_keys["workspace:notes", "member:bob"] = locked_keys["workspace:ideas", "member:bob"]

    with pytest.raises(DecryptionError):
        notes.log_in("bob").open_workspace("notes")

    # Make the next share with Bob go to Dave.
    public_keys["bob"] = public_keys["dave"]

    with pytest.raises(DecryptionError):
        notes.workspace.share("bob")


def test_existing_ids_are_kept(notes):
    with pytest.raises(AlreadyExistsError):
        create_member(notes.key_store, notes.server_key, "alice", "other password")

    with pytest.raises(AlreadyExistsError):
        notes.log_in("dave").create_workspace("notes")

    with pytest.raises(AlreadyExistsError):
        notes.workspace.create_document("plan")

    assert notes.read("alice") == b"secret plan"


def test_a_session_works_until_it_ends(notes):
    token = notes.log_in("bob").start_session(timedelta(days=1))
    other_token = notes.log_in("bob").start_session(timedelta(days=1))
    expired_token = notes.log_in("bob").start_session(timedelta(seconds=-1))

    bob = open_session(notes.key_store, notes.server_key, token)
    assert bob.member_id == "bob"
    assert bob.open_document("plan").decrypt(notes.encrypted_data) == b"secret plan"

    end_session(notes.key_store, token)
    open_session(notes.key_store, notes.server_key, other_token)

    for ended_token in (token, expired_token):
        with pytest.raises(AccessDeniedError):
            open_session(notes.key_store, notes.server_key, ended_token)


def test_a_wrong_session_token_is_rejected(notes):
    token = notes.log_in("bob").start_session(timedelta(days=1))
    token_with_wrong_key = token[:-64] + create_key().raw_bytes.hex()
    token_for_alice = "alice".encode().hex() + token[token.index("."):]

    for wrong_token in ("", "a.b.c", token_with_wrong_key, token_for_alice):
        with pytest.raises(AccessDeniedError):
            open_session(notes.key_store, notes.server_key, wrong_token)


def test_replacing_a_key_pair_ends_every_session(notes):
    token = notes.log_in("bob").start_session(timedelta(days=1))
    login_in_progress = notes.log_in("bob")
    notes.log_in("bob").replace_key_pair("new password")
    late_token = login_in_progress.start_session(timedelta(days=1))

    for old_token in (token, late_token):
        with pytest.raises(AccessDeniedError):
            open_session(notes.key_store, notes.server_key, old_token)
