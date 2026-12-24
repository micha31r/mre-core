from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from mre_auth import accounts
from mre_auth.database import DatabaseConnection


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


def check_admin(account_id: LoggedInAccountId, connection: DatabaseConnection) -> UUID:

    if not accounts.is_admin(connection, account_id):
        raise HTTPException(403, "Only an admin can do this.")

    return account_id


AdminAccountId = Annotated[UUID, Depends(check_admin)]
