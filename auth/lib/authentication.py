from typing import Annotated
from uuid import UUID

from fastapi import Cookie, Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from mre_auth import accounts
from mre_auth.database import DatabaseConnection


BearerCredentials = Annotated[
    HTTPAuthorizationCredentials | None,
    Depends(HTTPBearer(auto_error=False)),
]


# Browsers send the session in this cookie, which the login requests set. The
# __Host- prefix makes browsers refuse a cookie of this name from any other host,
# so a sibling subdomain cannot plant its own session.
SESSION_COOKIE = "__Host-session"

SessionCookie = Annotated[str | None, Cookie(alias=SESSION_COOKIE)]


def read_bearer_token(
    credentials: BearerCredentials,
    session_cookie: SessionCookie = None,
    sec_fetch_site: Annotated[str | None, Header()] = None,
) -> str:
    """
    Return the key from the Authorization header, or else the session cookie.
    """

    if credentials is not None:
        return credentials.credentials

    # Browsers also send the cookie with requests from sibling subdomains, and say
    # where a request comes from in this header.
    if session_cookie and sec_fetch_site in ("same-site", "cross-site"):
        raise HTTPException(403, "This request came from another website.")

    if session_cookie:
        return session_cookie

    raise HTTPException(401, "Log in, or send a key as Authorization: Bearer <key>.")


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
