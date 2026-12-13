from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hpke
from cryptography.hazmat.primitives.asymmetric import ec, mlkem
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from encryption_library.core.errors import DecryptionError


# The first byte of private keys, public keys and everything a KeyPair encrypts.
# Version 1 is HPKE with ML-KEM-1024 and P-384 combined.
KEY_PAIR_VERSION = b"\x01"

HPKE_SUITE = hpke.Suite(
    hpke.KEM.MLKEM1024_P384,
    hpke.KDF.HKDF_SHA384,
    hpke.AEAD.AES_256_GCM,
)

# Both keys are stored as the version byte, then the ML-KEM half, then the
# P-384 half.
MLKEM_PRIVATE_LENGTH = 64
MLKEM_PUBLIC_LENGTH = 1568
P384_PRIVATE_LENGTH = 48
P384_PUBLIC_LENGTH = 97
PRIVATE_KEY_LENGTH = 1 + MLKEM_PRIVATE_LENGTH + P384_PRIVATE_LENGTH
PUBLIC_KEY_LENGTH = 1 + MLKEM_PUBLIC_LENGTH + P384_PUBLIC_LENGTH


class KeyPair:
    # The secret itself. Keep it out of storage and logs.
    private_key: bytes

    public_key: bytes

    def __init__(self, private_key: bytes):
        _check_version_and_length(private_key, PRIVATE_KEY_LENGTH, "private key")
        private_halves = private_key[1:]
        mlkem_private_bytes = private_halves[:MLKEM_PRIVATE_LENGTH]
        p384_private_bytes = private_halves[MLKEM_PRIVATE_LENGTH:]

        mlkem_private_key = mlkem.MLKEM1024PrivateKey.from_seed_bytes(mlkem_private_bytes)
        p384_private_value = int.from_bytes(p384_private_bytes, "big")
        p384_private_key = ec.derive_private_key(p384_private_value, ec.SECP384R1())

        mlkem_public_bytes = mlkem_private_key.public_key().public_bytes_raw()
        p384_public_bytes = p384_private_key.public_key().public_bytes(
            Encoding.X962,
            PublicFormat.UncompressedPoint,
        )

        self.private_key = private_key
        self.public_key = KEY_PAIR_VERSION + mlkem_public_bytes + p384_public_bytes
        self._hpke_private_key = hpke.MLKEM1024P384PrivateKey(
            mlkem_private_key,
            p384_private_key,
        )

    def encrypt(self, data: bytes) -> bytes:
        return encrypt_for_public_key(self.public_key, data)

    def decrypt(self, encrypted_data: bytes) -> bytes:
        version = encrypted_data[:1]
        ciphertext = encrypted_data[1:]

        if version != KEY_PAIR_VERSION:
            raise DecryptionError("The encrypted data is empty or has an unknown version.")

        try:
            return HPKE_SUITE.decrypt(ciphertext, self._hpke_private_key)
        except InvalidTag as error:
            raise DecryptionError("The key pair is wrong, or the data was changed.") from error


def create_key_pair() -> KeyPair:
    mlkem_private_key = mlkem.MLKEM1024PrivateKey.generate()
    mlkem_private_bytes = mlkem_private_key.private_bytes_raw()

    p384_private_key = ec.generate_private_key(ec.SECP384R1())
    p384_private_value = p384_private_key.private_numbers().private_value
    p384_private_bytes = p384_private_value.to_bytes(P384_PRIVATE_LENGTH, "big")

    return KeyPair(KEY_PAIR_VERSION + mlkem_private_bytes + p384_private_bytes)


def encrypt_for_public_key(public_key: bytes, data: bytes) -> bytes:
    _check_version_and_length(public_key, PUBLIC_KEY_LENGTH, "public key")
    public_halves = public_key[1:]
    mlkem_public_bytes = public_halves[:MLKEM_PUBLIC_LENGTH]
    p384_public_bytes = public_halves[MLKEM_PUBLIC_LENGTH:]

    try:
        mlkem_public_key = mlkem.MLKEM1024PublicKey.from_public_bytes(mlkem_public_bytes)
        p384_public_key = ec.EllipticCurvePublicKey.from_encoded_point(
            ec.SECP384R1(),
            p384_public_bytes,
        )

    # The library's own message can wrongly blame the length.
    except ValueError as error:
        raise ValueError("The public key is damaged or is not a public key.") from error

    hpke_public_key = hpke.MLKEM1024P384PublicKey(mlkem_public_key, p384_public_key)
    return KEY_PAIR_VERSION + HPKE_SUITE.encrypt(data, hpke_public_key)


def _check_version_and_length(key_bytes: bytes, expected_length: int, key_name: str) -> None:
    if len(key_bytes) != expected_length:
        raise ValueError(f"A {key_name} must be {expected_length} bytes, not {len(key_bytes)}.")

    if not key_bytes.startswith(KEY_PAIR_VERSION):
        raise ValueError(f"The {key_name} has an unknown version.")
