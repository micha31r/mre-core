class DecryptionError(Exception):
    """Report that data could not be decrypted or unlocked.

    Raised for a wrong key, password or context, for changed or shortened data,
    and for data with an unknown version number.
    """
