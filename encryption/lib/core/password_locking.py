import nacl.utils, unicodedata
from nacl.pwhash import argon2id
from nacl.secret import Aead

from encryption_library.core.errors import DecryptionError
from encryption_library.core.key import Key
from encryption_library.core.key_pair import KeyPair


# The first byte of every locked private key. Version 1 is Argon2id with the
# MODERATE limits. Changing the limits needs a new version, because the same
# limits are needed to unlock.
LOCKING_VERSION = b"\x01"

PRIVATE_KEY_CONTEXT = "private_key"


def lock_private_key(key_pair: KeyPair, password: str) -> bytes:
    """Lock a private key with a password.

    Returns the locked private key, which is safe to store. Locking is slow on
    purpose, so that guessing passwords is slow too.
    """
    salt = nacl.utils.random(argon2id.SALTBYTES)
    password_key = _create_key_from_password(password, salt)
    encrypted_private_key = password_key.encrypt(key_pair.private_key, PRIVATE_KEY_CONTEXT)
    return LOCKING_VERSION + salt + encrypted_private_key


def unlock_private_key(locked_private_key: bytes, password: str) -> KeyPair:
    """Unlock the result of `lock_private_key` and return the key pair.

    Raises DecryptionError if the password is wrong, if the locked private key
    was changed or shortened, or if its version number is unknown.
    """
    version = locked_private_key[:1]
    salt_end = 1 + argon2id.SALTBYTES
    salt = locked_private_key[1:salt_end]
    encrypted_private_key = locked_private_key[salt_end:]

    if version != LOCKING_VERSION:
        raise DecryptionError("The locked private key is empty or has an unknown version.")

    if len(salt) != argon2id.SALTBYTES:
        raise DecryptionError("The locked private key is too short.")

    password_key = _create_key_from_password(password, salt)
    private_key = password_key.decrypt(encrypted_private_key, PRIVATE_KEY_CONTEXT)
    return KeyPair(private_key)


def _create_key_from_password(password: str, salt: bytes) -> Key:
    """Turn a password and a salt into a key.

    Returns the same key every time for the same password and salt.
    """

    # Devices can type the same character as different bytes. Normalizing makes
    # them equal, so a user is not locked out on another device.
    normalized_password = unicodedata.normalize("NFKC", password)

    raw_bytes = argon2id.kdf(
        Aead.KEY_SIZE,
        normalized_password.encode(),
        salt,
        opslimit=argon2id.OPSLIMIT_MODERATE,
        memlimit=argon2id.MEMLIMIT_MODERATE,
    )
    return Key(raw_bytes)
