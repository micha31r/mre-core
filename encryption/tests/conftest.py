import pytest
from nacl.pwhash import argon2id


class MemoryKeyStore:
    def __init__(self):
        self.public_keys = {}
        self.locked_keys = {}

    def save_public_key(self, member_id, public_key):
        self.public_keys[member_id] = public_key

    def load_public_key(self, member_id):
        return self.public_keys[member_id]

    def save_locked_key(self, key_id, holder_id, locked_key):
        self.locked_keys[key_id, holder_id] = locked_key

    def load_locked_keys(self, key_id):
        found_keys = {}

        for (saved_key_id, holder_id), locked_key in self.locked_keys.items():
            if saved_key_id == key_id:
                found_keys[holder_id] = locked_key

        return found_keys

    def load_locked_keys_held_by(self, holder_id):
        found_keys = {}

        for (key_id, saved_holder_id), locked_key in self.locked_keys.items():
            if saved_holder_id == holder_id:
                found_keys[key_id] = locked_key

        return found_keys

    def delete_locked_key(self, key_id, holder_id):
        self.locked_keys.pop((key_id, holder_id), None)


@pytest.fixture
def key_store():
    return MemoryKeyStore()


@pytest.fixture
def fast_passwords(monkeypatch):
    """
    Make password locking fast, because the real limits are slow on purpose.
    """
    monkeypatch.setattr(argon2id, "OPSLIMIT_MODERATE", argon2id.OPSLIMIT_MIN)
    monkeypatch.setattr(argon2id, "MEMLIMIT_MODERATE", argon2id.MEMLIMIT_MIN)
