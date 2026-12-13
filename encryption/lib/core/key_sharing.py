from encryption_library.core.errors import DecryptionError
from encryption_library.core.key import Key
from encryption_library.core.key_pair import KeyPair, encrypt_for_public_key


def share_key(key: Key, recipient_public_key: bytes) -> bytes:
    return encrypt_for_public_key(recipient_public_key, key.raw_bytes)


def open_shared_key(shared_key: bytes, key_pair: KeyPair) -> Key:
    raw_bytes = key_pair.decrypt(shared_key)

    # Anyone can encrypt any data for a public key, so check that it is a key.
    try:
        return Key(raw_bytes)
    except ValueError as error:
        raise DecryptionError("The decrypted data is not a key.") from error
