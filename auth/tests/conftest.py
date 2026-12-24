import base64, hashlib, json, os, psycopg, pytest
from importlib.resources import files

import cbor2
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from mre_auth import emails
from mre_auth.authentication import AdminAccountId, LoggedInAccountId
from mre_auth.errors import report_bad_input
from mre_auth.routes import router
from psycopg.conninfo import make_conninfo


AUTH_TABLES = sorted(files("mre_auth.tables").iterdir(), key=lambda file: file.name)
PASSWORD = "a long password"
PASSKEY_ORIGIN = "https://example.com"

app = FastAPI()
app.exception_handler(RequestValidationError)(report_bad_input)
app.include_router(router)


@app.get("/account_id")
def get_account_id(account_id: LoggedInAccountId):
    return account_id


@app.get("/admin_only")
def get_admin_account_id(account_id: AdminAccountId):
    return account_id


class AuthClient:
    def __init__(self, sent_emails):
        self.http = TestClient(app)
        self.sent_emails = sent_emails

    def send(self, method, path, token=None, **options):
        headers = {}

        if token is not None:
            headers["Authorization"] = f"Bearer {token}"

        return self.http.request(method, path, headers=headers, **options)

    def sign_up(self, email, password=PASSWORD):
        credentials = {
            "email": email,
            "password": password,
        }
        return self.send("POST", "/v1/signup", json=credentials)

    def log_in(self, email, password=PASSWORD):
        credentials = {
            "email": email,
            "password": password,
        }
        return self.send("POST", "/v1/login", json=credentials)

    def create_account(self, email, password=PASSWORD):
        assert self.sign_up(email, password).status_code == 204
        confirmation = {
            "email": email,
            "code": read_code(self.sent_emails),
        }
        assert self.send("POST", "/v1/email/confirm", json=confirmation).status_code == 204

    def log_in_as_new_account(self, email):
        self.create_account(email)
        return self.log_in(email).json()["session_token"]

    def is_logged_in(self, session_token):
        return self.send("GET", "/account_id", session_token).status_code == 200


def read_code(sent_emails):
    text = sent_emails[-1][2]
    return text.split("\n\n")[1]


def to_base64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def from_base64url(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


class SoftwarePasskey:
    """
    Answers passkey requests the way a phone or security key does, so the tests
    can check real signatures.
    """

    def __init__(self, origin=PASSKEY_ORIGIN):
        self.origin = origin
        self.private_key = ec.generate_private_key(ec.SECP256R1())
        self.credential_id = os.urandom(16)
        self.sign_count = 0

    def create(self, options):
        client_data = self._client_data("webauthn.create", options["challenge"])
        public_numbers = self.private_key.public_key().public_numbers()
        cose_key = {
            1: 2,
            3: -7,
            -1: 1,
            -2: public_numbers.x.to_bytes(32, "big"),
            -3: public_numbers.y.to_bytes(32, "big"),
        }
        attested_data = (
            bytes(16)
            + len(self.credential_id).to_bytes(2, "big")
            + self.credential_id
            + cbor2.dumps(cose_key)
        )
        authenticator_data = self._authenticator_data(options["rp"]["id"], 0x41) + attested_data
        attestation = {
            "fmt": "none",
            "attStmt": {},
            "authData": authenticator_data,
        }
        response = {
            "clientDataJSON": to_base64url(client_data),
            "attestationObject": to_base64url(cbor2.dumps(attestation)),
        }
        return self._credential(response)

    def get(self, options):
        client_data = self._client_data("webauthn.get", options["challenge"])
        self.sign_count += 1
        authenticator_data = self._authenticator_data(options["rpId"], 0x01)
        signed_data = authenticator_data + hashlib.sha256(client_data).digest()
        signature = self.private_key.sign(signed_data, ec.ECDSA(hashes.SHA256()))
        response = {
            "clientDataJSON": to_base64url(client_data),
            "authenticatorData": to_base64url(authenticator_data),
            "signature": to_base64url(signature),
        }
        return self._credential(response)

    def _client_data(self, ceremony, challenge):
        client_data = {
            "type": ceremony,
            "challenge": challenge,
            "origin": self.origin,
            "crossOrigin": False,
        }
        return json.dumps(client_data).encode()

    def _authenticator_data(self, rp_id, flags):
        rp_id_hash = hashlib.sha256(rp_id.encode()).digest()
        return rp_id_hash + bytes([flags]) + self.sign_count.to_bytes(4, "big")

    def _credential(self, response):
        return {
            "id": to_base64url(self.credential_id),
            "rawId": to_base64url(self.credential_id),
            "type": "public-key",
            "response": response,
            "clientExtensionResults": {},
        }


@pytest.fixture
def database(monkeypatch):
    """
    Create empty tables in their own Postgres schema, so that the tests leave
    any other tables in the database alone.
    """
    database_url = make_conninfo(
        os.environ["TEST_DATABASE_URL"],
        options="-c search_path=auth_test",
    )
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("APP_NAME", "Notes")
    monkeypatch.setenv("PASSKEY_RP_ID", "example.com")
    monkeypatch.setenv("PASSKEY_ORIGIN", PASSKEY_ORIGIN)
    monkeypatch.delenv("SIGN_UP", raising=False)

    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute("DROP SCHEMA IF EXISTS auth_test CASCADE")
        connection.execute("CREATE SCHEMA auth_test")

        for file in AUTH_TABLES:
            connection.execute(file.read_bytes())

        yield connection
        connection.execute("DROP SCHEMA auth_test CASCADE")


@pytest.fixture
def client(database, sent_emails):
    return AuthClient(sent_emails)


@pytest.fixture
def sent_emails():
    """
    Collect emails instead of sending them, as (address, subject, text).
    """
    sent = []

    def collect_email(to_address, subject, text):
        email = (to_address, subject, text)
        sent.append(email)

    emails.set_email_sender(collect_email)
    yield sent
    emails.set_email_sender(emails.send_email_with_smtp)
    emails.set_email_writer(emails.write_default_email)
