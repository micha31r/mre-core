import nacl.utils
from nacl.exceptions import CryptoError
from nacl.secret import Aead

from encryption_library.core.errors import DecryptionError


# The first byte of everything a Key encrypts. Version 1 is XChaCha20-Poly1305.
ENCRYPTION_VERSION = b"\x01"


class Key:
    # The secret itself. Keep it out of storage and logs.
    raw_bytes: bytes

    def __init__(self, raw_bytes: bytes):
        if len(raw_bytes) != Aead.KEY_SIZE:
            raise ValueError(f"A key must be {Aead.KEY_SIZE} bytes, not {len(raw_bytes)}.")

        self.raw_bytes = raw_bytes

    def encrypt(self, data: bytes, context: str) -> bytes:
        """
        Encrypt data and return bytes that are safe to store.

        The context says what the data belongs to, such as "document:42". The same
        context is needed to decrypt.
        """
        context_bytes = context.encode()
        ciphertext = Aead(self.raw_bytes).encrypt(data, aad=context_bytes)
        return ENCRYPTION_VERSION + ciphertext

    def decrypt(self, encrypted_data: bytes, context: str) -> bytes:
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
    raw_bytes = nacl.utils.random(Aead.KEY_SIZE)
    return Key(raw_bytes)
