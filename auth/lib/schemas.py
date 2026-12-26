from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from pydantic import BaseModel, Field


# Postgres cannot store a null character in text.
Text = Annotated[str, Field(pattern=r"^[^\x00]*$")]
Name = Annotated[Text, Field(min_length=1)]
Email = Annotated[str, Field(pattern=r"^[^@\s\x00]+@[^@\s\x00]+$", max_length=254)]
NewPassword = Annotated[Text, Field(min_length=12)]
AgreementType = Annotated[Name, Field(max_length=100)]
CodeChallenge = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{43}$")]

# What the browser returns from navigator.credentials, as JSON.
PasskeyCredential = dict[str, Any]
PasskeyOptions = dict[str, Any]


class SignUpRequest(BaseModel):
    email: Email
    password: NewPassword


class SignUpStatus(BaseModel):
    open: bool


class LogInRequest(BaseModel):
    email: Text
    password: Text


class LogInResult(BaseModel):
    # One of the two tokens is set: a session token, or a token for the second step.
    session_token: str | None
    two_factor_token: str | None
    two_factor_methods: list[str]


class CodeLogInRequest(BaseModel):
    two_factor_token: Text
    code: Text


class PasskeyLogInStartRequest(BaseModel):
    two_factor_token: Text


class PasskeyLogInFinishRequest(BaseModel):
    two_factor_token: Text
    credential: PasskeyCredential


class CreatedSession(BaseModel):
    session_token: str


class AppLogInStartRequest(BaseModel):
    code_challenge: CodeChallenge


class AppLogInCode(BaseModel):
    code: str


class AppLogInFinishRequest(BaseModel):
    code: Text
    code_verifier: Text


class PasswordRequest(BaseModel):
    password: Text


class ChangePasswordRequest(BaseModel):
    password: Text
    new_password: NewPassword


class ForgotPasswordRequest(BaseModel):
    email: Text


class ResetPasswordRequest(BaseModel):
    email: Text
    code: Text
    new_password: NewPassword


class ChangeEmailRequest(BaseModel):
    password: Text
    new_email: Email


class ResendCodeRequest(BaseModel):
    email: Text


class ConfirmEmailRequest(BaseModel):
    email: Text
    code: Text


class TotpSetUp(BaseModel):
    # Authenticator apps read this link from a QR code.
    uri: str


class TotpEnableRequest(BaseModel):
    code: Text


class RecoveryCodes(BaseModel):
    # Shown only once. Empty when two-factor authentication was already on.
    recovery_codes: list[str]


class PasskeyRegisterFinishRequest(BaseModel):
    name: Name
    credential: PasskeyCredential


class Passkey(BaseModel):
    id: UUID
    name: str


class RegisteredPasskey(Passkey):
    # Shown only once. Empty when two-factor authentication was already on.
    recovery_codes: list[str]


class Account(BaseModel):
    id: UUID
    email: str
    is_admin: bool
    totp: bool
    passkeys: list[Passkey]
    recovery_codes_left: int


class SignAgreementRequest(BaseModel):
    type: AgreementType
    version: Annotated[Name, Field(max_length=100)]
    app: Annotated[Name, Field(max_length=100)]


class SignedAgreement(BaseModel):
    type: str
    version: str
    app: str
    signed_at: datetime
