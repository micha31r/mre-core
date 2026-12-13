class AccessDeniedError(Exception):
    """Report that a member opened something that is not shared with them.

    Also raised when unlocking a member who does not exist.
    """


class AlreadyExistsError(Exception):
    """Report that an ID is already used.

    Raised before anything is saved, so existing keys are never overwritten.
    """
