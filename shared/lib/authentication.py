from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from shared_library import accounts
from shared_library.database import DatabaseConnection


BearerCredentials = Annotated[
    HTTPAuthorizationCredentials | None,
    Depends(HTTPBearer(auto_error=False)),
]


def read_bearer_token(credentials: BearerCredentials) -> str:
    if credentials is None:
        raise HTTPException(401, "Send a key as Authorization: Bearer <key>.")

    return credentials.credentials


BearerToken = Annotated[str, Depends(read_bearer_token)]


def check_session(session_token: BearerToken, connection: DatabaseConnection) -> UUID:
    account_id = accounts.find_account_id(connection, session_token)

    if account_id is None:
        raise HTTPException(401, "The session token is wrong or has expired.")

    return account_id


LoggedInAccountId = Annotated[UUID, Depends(check_session)]
