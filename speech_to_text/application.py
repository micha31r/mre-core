import httpx, logging, os, psycopg
from collections.abc import Iterator
from typing import Annotated
from uuid import UUID

from deepgram.core.api_error import ApiError
from deepgram.errors import BadRequestError
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg import Connection
from psycopg.rows import DictRow, dict_row

from speech_to_text import accounts, service_keys
from speech_to_text.api_schemas import (
    CorrectedText,
    CorrectRequest,
    CreatedSession,
    GeneratedServiceKey,
    GenerateServiceKeyRequest,
    LogInRequest,
    ServiceKeyList,
    SignUpRequest,
    Transcription,
    Vocabulary,
)
from speech_to_text.correct_transcripts import CorrectionError, correct_transcripts
from speech_to_text.transcribe import transcribe


logger = logging.getLogger(__name__)

app = FastAPI(title="Speech to text")


@app.exception_handler(RequestValidationError)
def report_bad_input(request: Request, error: RequestValidationError) -> JSONResponse:
    """
    Return where the input is wrong and why, without the input itself. It can hold
    a password or private details.
    """
    problems = []

    for problem in error.errors():
        location_and_reason = {
            "loc": problem["loc"],
            "msg": problem["msg"],
        }
        problems.append(location_and_reason)

    return JSONResponse({"detail": problems}, status_code=422)


def connect_to_database() -> Connection[DictRow]:
    """
    Prepared statements are off, because a pooled Postgres URL can send each
    transaction to a different server connection.
    """
    return psycopg.connect(
        os.environ["DATABASE_URL"],
        prepare_threshold=None,
        row_factory=dict_row,
    )


def open_connection() -> Iterator[Connection[DictRow]]:
    """
    Open a connection for one request, which commits unless the request fails.
    """

    with connect_to_database() as connection:
        yield connection


# The function scope commits before the response is sent, so a client is told of
# success only after its data is saved.
DatabaseConnection = Annotated[
    Connection[DictRow],
    Depends(open_connection, scope="function"),
]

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


def check_service_key(service_key: BearerToken) -> None:
    """
    Use a connection of its own, so that none stays open during the long calls to
    Deepgram and the LLM.
    """

    with connect_to_database() as connection:
        is_valid = service_keys.is_service_key(connection, service_key)

    if not is_valid:
        raise HTTPException(401, "The service key is wrong.")


LoggedInAccountId = Annotated[UUID, Depends(check_session)]


@app.post("/v1/signup", status_code=204)
def sign_up(request: SignUpRequest, connection: DatabaseConnection) -> None:
    if not accounts.sign_up(connection, request.email, request.password):
        raise HTTPException(409, "This email already has an account.")


@app.post("/v1/login")
def log_in(request: LogInRequest, connection: DatabaseConnection) -> CreatedSession:
    session_token = accounts.log_in(connection, request.email, request.password)

    if session_token is None:
        raise HTTPException(401, "The email or password is wrong.")

    return CreatedSession(session_token=session_token)


@app.post("/v1/logout", status_code=204, dependencies=[Depends(check_session)])
def log_out(session_token: BearerToken, connection: DatabaseConnection) -> None:
    accounts.log_out(connection, session_token)


@app.post("/v1/keys/generate", status_code=201)
def generate_service_key(
    request: GenerateServiceKeyRequest,
    account_id: LoggedInAccountId,
    connection: DatabaseConnection,
) -> GeneratedServiceKey:
    return service_keys.generate_service_key(connection, account_id, request.name)


@app.get("/v1/keys")
def list_service_keys(
    account_id: LoggedInAccountId,
    connection: DatabaseConnection,
) -> ServiceKeyList:
    return ServiceKeyList(keys=service_keys.list_service_keys(connection, account_id))


@app.delete("/v1/keys/{key_id}", status_code=204)
def delete_service_key(
    key_id: UUID,
    account_id: LoggedInAccountId,
    connection: DatabaseConnection,
) -> None:
    if not service_keys.delete_service_key(connection, account_id, key_id):
        raise HTTPException(404, "You have no service key with this ID.")


@app.post("/v1/transcribe", dependencies=[Depends(check_service_key)])
def transcribe_audio(
    audio: Annotated[bytes, File()],
    vocabulary: Annotated[Vocabulary, Form()] = [],
) -> Transcription:
    try:
        transcript = transcribe(audio, vocabulary)
    except BadRequestError:
        raise HTTPException(422, "The audio could not be read.")
    except (ApiError, httpx.HTTPError):
        logger.exception("Deepgram failed.")
        raise HTTPException(502, "The audio could not be transcribed. Try again.")

    return Transcription(transcript=transcript)


@app.post("/v1/correct", dependencies=[Depends(check_service_key)])
def correct(request: CorrectRequest) -> CorrectedText:
    spoken_transcripts = [transcript for transcript in request.transcripts if transcript]

    if not spoken_transcripts:
        return CorrectedText(text="")

    try:
        text = correct_transcripts(spoken_transcripts, request.context)
    except CorrectionError:
        logger.exception("The LLM failed.")
        raise HTTPException(502, "The transcripts could not be corrected. Try again.")

    return CorrectedText(text=text)
