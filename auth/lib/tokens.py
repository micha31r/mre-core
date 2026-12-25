import hashlib, secrets


CODE_ALPHABET = "abcdefghijklmnopqrstuvwxyz234567"


def create_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def create_code() -> str:
    """
    Return a code that a person can type but nobody can guess, such as
    "k7mq-x2pa-4hdt-w3rv".
    """
    groups = ["".join(secrets.choice(CODE_ALPHABET) for _ in range(4)) for _ in range(4)]
    return "-".join(groups)


def hash_code(code: str) -> bytes:
    """
    Hash a code that a person typed, with or without dashes and spaces, in any
    case.
    """
    characters = code.replace("-", "").replace(" ", "").lower()
    return hash_token(characters)
