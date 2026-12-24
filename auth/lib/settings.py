import os

from fastapi import HTTPException


def require_setting(name: str) -> str:
    """
    Return the environment variable, or refuse the request with a 503 if it is not
    set. Each service sets only the variables of the features it uses.
    """
    value = os.environ.get(name)

    if not value:
        raise HTTPException(503, f"This service needs the {name} setting for this request.")

    return value
