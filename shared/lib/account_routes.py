from fastapi import APIRouter, Depends, HTTPException

from shared_library import accounts
from shared_library.authentication import BearerToken, check_session
from shared_library.database import DatabaseConnection
from shared_library.schemas import CreatedSession, LogInRequest, SignUpRequest


router = APIRouter()


@router.post("/v1/signup", status_code=204)
def sign_up(request: SignUpRequest, connection: DatabaseConnection) -> None:
    if not accounts.sign_up(connection, request.email, request.password):
        raise HTTPException(409, "This email already has an account.")


@router.post("/v1/login")
def log_in(request: LogInRequest, connection: DatabaseConnection) -> CreatedSession:
    session_token = accounts.log_in(connection, request.email, request.password)

    if session_token is None:
        raise HTTPException(401, "The email or password is wrong.")

    return CreatedSession(session_token=session_token)


@router.post("/v1/logout", status_code=204, dependencies=[Depends(check_session)])
def log_out(session_token: BearerToken, connection: DatabaseConnection) -> None:
    accounts.log_out(connection, session_token)
