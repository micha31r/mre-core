import nacl.utils
from nacl.exceptions import CryptoError
from nacl.secret import Aead

from encryption_library.core.errors import DecryptionError


# The first byte of everything a Key encrypts. Version 1 is XChaCha20-Poly1305.
ENCRYPTION_VERSION = b"\x01"


class Key:
    """Encrypt and decrypt data with one secret key.

    Used for workspace keys, document keys and master keys. Printing a Key does
    not show the secret, but `raw_bytes` is the secret itself, so never store or
    log it.
    """

    raw_bytes: bytes

    def __init__(self, raw_bytes: bytes):
        """Create a key from its 32 secret bytes.

        Raises ValueError if there are not exactly 32 bytes.
        """
        if len(raw_bytes) != Aead.KEY_SIZE:
            raise ValueError(f"A key must be {Aead.KEY_SIZE} bytes, not {len(raw_bytes)}.")

        self.raw_bytes = raw_bytes

    def encrypt(self, data: bytes, context: str) -> bytes:
        """Encrypt data and return bytes that are safe to store.

        The context says what the data belongs to, such as "document:42". It is
        not stored in the result, and the same context is needed to decrypt.
        Encrypting the same data twice gives different results.
        """
        context_bytes = context.encode()
        ciphertext = Aead(self.raw_bytes).encrypt(data, aad=context_bytes)
        return ENCRYPTION_VERSION + ciphertext

    def decrypt(self, encrypted_data: bytes, context: str) -> bytes:
        """Decrypt the result of `encrypt` and return the original data.

        Raises DecryptionError if the key or context is wrong, if the data was
        changed or shortened, or if its version number is unknown.
        """
        version = encrypted_data[:1]
        ciphertext = encrypted_data[1:]

        if version != ENCRYPTION_VERSION:
            raise DecryptionError("The encrypted data is empty or has an unknown version.")

        context_bytes = context.encode()

        try:
            return Aead(self.raw_bytes).decrypt(ciphertext, aad=context_bytes)

        # PyNaCl raises a plain ValueError instead of CryptoError when the data
        # is too short to be something it encrypted.
        except (CryptoError, ValueError) as error:
            raise DecryptionError(
                "The key, password or context is wrong, or the data was changed."
            ) from error


def create_key() -> Key:
    """Create a new random key and return it.

    Every call returns a different key.
    """
    raw_bytes = nacl.utils.random(Aead.KEY_SIZE)
    return Key(raw_bytes)
