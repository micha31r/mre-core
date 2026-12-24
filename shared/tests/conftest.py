import os, psycopg, pytest
from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo
from shared_library import account_routes
from shared_library.authentication import LoggedInAccountId
from shared_library.bad_input import report_bad_input


ACCOUNTS_SCHEMA = Path(__file__).parent.parent / "database" / "accounts.sql"

app = FastAPI()
app.exception_handler(RequestValidationError)(report_bad_input)
app.include_router(account_routes.router)


@app.get("/account_id")
def get_account_id(account_id: LoggedInAccountId):
    return account_id


class AccountClient:
    def __init__(self):
        self.http = TestClient(app)

    def sign_up(self, email, password):
        credentials = {
            "email": email,
            "password": password,
        }
        return self.http.post("/v1/signup", json=credentials)

    def log_in(self, email, password):
        credentials = {
            "email": email,
            "password": password,
        }
        return self.http.post("/v1/login", json=credentials)

    def log_out(self, session_token):
        headers = {"Authorization": f"Bearer {session_token}"}
        return self.http.post("/v1/logout", headers=headers)

    def get_account_id(self, session_token):
        headers = {"Authorization": f"Bearer {session_token}"}
        return self.http.get("/account_id", headers=headers)


@pytest.fixture
def database(monkeypatch):
    """
    Create empty tables in their own Postgres schema, so that the tests leave
    any other tables in the database alone.
    """
    database_url = make_conninfo(
        os.environ["TEST_DATABASE_URL"],
        options="-c search_path=shared_test",
    )
    monkeypatch.setenv("DATABASE_URL", database_url)

    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute("DROP SCHEMA IF EXISTS shared_test CASCADE")
        connection.execute("CREATE SCHEMA shared_test")
        connection.execute(ACCOUNTS_SCHEMA.read_bytes())
        yield connection
        connection.execute("DROP SCHEMA shared_test CASCADE")


@pytest.fixture
def client(database):
    return AccountClient()
