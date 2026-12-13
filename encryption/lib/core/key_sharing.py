from encryption_library.core.errors import DecryptionError
from encryption_library.core.key import Key
from encryption_library.core.key_pair import KeyPair, encrypt_for_public_key


def share_key(key: Key, recipient_public_key: bytes) -> bytes:
    """Lock a copy of a key so only the recipient can open it.

    Returns the locked copy, which is safe to store. Raises ValueError if the
    public key is malformed.
    """
    return encrypt_for_public_key(recipient_public_key, key.raw_bytes)


def open_shared_key(shared_key: bytes, key_pair: KeyPair) -> Key:
    """Open a locked copy made by `share_key` and return the key inside.

    Raises DecryptionError if the copy was made for another key pair, was changed
    or shortened, has an unknown version, or does not contain a key.
    """
    raw_bytes = key_pair.decrypt(shared_key)

    # Anyone can encrypt any data for a public key, so check that it is a key.
    try:
        return Key(raw_bytes)
    except ValueError as error:
        raise DecryptionError("The decrypted data is not a key.") from error
