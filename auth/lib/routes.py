import smtplib
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from psycopg import Connection
from psycopg.rows import DictRow

from auth_library import accounts, emails, passkeys, two_factor
from auth_library.authentication import BearerToken, LoggedInAccountId, check_session
from auth_library.database import DatabaseConnection
from auth_library.schemas import (
    Account,
    ChangeEmailRequest,
    ChangePasswordRequest,
    CodeLogInRequest,
    ConfirmEmailRequest,
    CreatedSession,
    ForgotPasswordRequest,
    LogInRequest,
    LogInResult,
    Passkey,
    PasskeyLogInFinishRequest,
    PasskeyLogInStartRequest,
    PasskeyOptions,
    PasskeyRegisterFinishRequest,
    PasswordRequest,
    RecoveryCodes,
    RegisteredPasskey,
    ResetPasswordRequest,
    SignUpRequest,
    TotpEnableRequest,
    TotpSetUp,
)
from auth_library.two_factor import PendingLogin


router = APIRouter()


def require_password(connection: Connection[DictRow], account_id: UUID, password: str) -> None:
    """
    Refuse the request unless the password is right. Every change to how an
    account signs in asks for it, so a stolen session token cannot take over.
    """

    if not accounts.check_password(connection, account_id, password):
        raise HTTPException(403, "The password is wrong.")


def require_pending_login(connection: Connection[DictRow], two_factor_token: str) -> PendingLogin:
    pending_login = two_factor.find_pending_login(connection, two_factor_token)

    if pending_login is None:
        raise HTTPException(401, "The login has expired. Log in again.")

    return pending_login


def finish_second_step(
    connection: Connection[DictRow],
    two_factor_token: str,
    account_id: UUID,
    is_right: bool,
) -> CreatedSession:
    if not is_right:
        two_factor.record_failed_attempt(connection, two_factor_token)
        raise HTTPException(401, "The second step is wrong.")

    two_factor.end_pending_login(connection, two_factor_token)
    return CreatedSession(session_token=accounts.create_session(connection, account_id))


@router.post("/v1/signup", status_code=204)
def sign_up(request: SignUpRequest, connection: DatabaseConnection) -> None:
    account_id = accounts.sign_up(connection, request.email, request.password)

    if account_id is None:
        raise HTTPException(409, "This email already has an account.")

    try:
        emails.send_verification_code(connection, account_id, request.email.lower())
    except (smtplib.SMTPException, OSError):
        raise HTTPException(502, "The email could not be sent. Try again.")


@router.post("/v1/login")
def log_in(request: LogInRequest, connection: DatabaseConnection) -> LogInResult:
    account_id = accounts.find_account_by_password(connection, request.email, request.password)

    if account_id is None:
        raise HTTPException(401, "The email or password is wrong.")

    if not accounts.is_email_verified(connection, account_id):
        raise HTTPException(403, "Confirm your email with the code we sent first.")

    methods = two_factor.list_methods(connection, account_id)

    if not methods:
        session_token = accounts.create_session(connection, account_id)
        return LogInResult(
            session_token=session_token,
            two_factor_token=None,
            two_factor_methods=[],
        )

    two_factor_token = two_factor.start_pending_login(connection, account_id)
    return LogInResult(
        session_token=None,
        two_factor_token=two_factor_token,
        two_factor_methods=methods,
    )


@router.post("/v1/login/totp")
def log_in_with_totp(request: CodeLogInRequest, connection: DatabaseConnection) -> CreatedSession:
    pending_login = require_pending_login(connection, request.two_factor_token)
    is_right = two_factor.check_totp_code(connection, pending_login.account_id, request.code)
    return finish_second_step(
        connection,
        request.two_factor_token,
        pending_login.account_id,
        is_right,
    )


@router.post("/v1/login/recovery_code")
def log_in_with_recovery_code(
    request: CodeLogInRequest,
    connection: DatabaseConnection,
) -> CreatedSession:
    pending_login = require_pending_login(connection, request.two_factor_token)
    is_right = two_factor.use_recovery_code(connection, pending_login.account_id, request.code)
    return finish_second_step(
        connection,
        request.two_factor_token,
        pending_login.account_id,
        is_right,
    )


@router.post("/v1/login/passkey/start")
def start_passkey_log_in(
    request: PasskeyLogInStartRequest,
    connection: DatabaseConnection,
) -> PasskeyOptions:
    pending_login = require_pending_login(connection, request.two_factor_token)
    options, challenge = passkeys.start_authentication(connection, pending_login.account_id)
    two_factor.save_passkey_challenge(connection, request.two_factor_token, challenge)
    return options


@router.post("/v1/login/passkey/finish")
def finish_passkey_log_in(
    request: PasskeyLogInFinishRequest,
    connection: DatabaseConnection,
) -> CreatedSession:
    pending_login = require_pending_login(connection, request.two_factor_token)
    is_right = False

    if pending_login.passkey_challenge is not None:
        is_right = passkeys.finish_authentication(
            connection,
            pending_login.account_id,
            pending_login.passkey_challenge,
            request.credential,
        )

    return finish_second_step(
        connection,
        request.two_factor_token,
        pending_login.account_id,
        is_right,
    )


@router.post("/v1/logout", status_code=204, dependencies=[Depends(check_session)])
def log_out(session_token: BearerToken, connection: DatabaseConnection) -> None:
    accounts.log_out(connection, session_token)


@router.get("/v1/account")
def get_account(account_id: LoggedInAccountId, connection: DatabaseConnection) -> Account:
    passkey_list = [
        Passkey(id=passkey.id, name=passkey.name)
        for passkey in passkeys.list_passkeys(connection, account_id)
    ]
    return Account(
        email=accounts.find_email(connection, account_id),
        totp="totp" in two_factor.list_methods(connection, account_id),
        passkeys=passkey_list,
        recovery_codes_left=two_factor.count_recovery_codes(connection, account_id),
    )


@router.post("/v1/password/change", status_code=204)
def change_password(
    request: ChangePasswordRequest,
    account_id: LoggedInAccountId,
    session_token: BearerToken,
    connection: DatabaseConnection,
) -> None:
    require_password(connection, account_id, request.password)
    accounts.change_password(connection, account_id, request.new_password, session_token)


@router.post("/v1/password/forgot", status_code=204)
def forgot_password(request: ForgotPasswordRequest, connection: DatabaseConnection) -> None:
    try:
        emails.request_password_reset(connection, request.email)
    except (smtplib.SMTPException, OSError):
        raise HTTPException(502, "The email could not be sent. Try again.")


@router.post("/v1/password/reset", status_code=204)
def reset_password(request: ResetPasswordRequest, connection: DatabaseConnection) -> None:
    if not emails.reset_password(connection, request.token, request.new_password):
        raise HTTPException(401, "The code is wrong or has expired.")


@router.post("/v1/email/change", status_code=204)
def change_email(
    request: ChangeEmailRequest,
    account_id: LoggedInAccountId,
    connection: DatabaseConnection,
) -> None:
    require_password(connection, account_id, request.password)

    try:
        is_sent = emails.request_email_change(connection, account_id, request.new_email)
    except (smtplib.SMTPException, OSError):
        raise HTTPException(502, "The email could not be sent. Try again.")

    if not is_sent:
        raise HTTPException(409, "This email already has an account.")


@router.post("/v1/email/confirm", status_code=204)
def confirm_email(request: ConfirmEmailRequest, connection: DatabaseConnection) -> None:
    result = emails.confirm_email(connection, request.token)

    if result == "wrong_token":
        raise HTTPException(401, "The code is wrong or has expired.")

    if result == "email_taken":
        raise HTTPException(409, "This email already has an account.")


@router.post("/v1/totp/setup")
def set_up_totp(
    request: PasswordRequest,
    account_id: LoggedInAccountId,
    connection: DatabaseConnection,
) -> TotpSetUp:
    require_password(connection, account_id, request.password)
    email = accounts.find_email(connection, account_id)
    uri = two_factor.set_up_totp(connection, account_id, email)

    if uri is None:
        raise HTTPException(409, "The authenticator app is already on.")

    return TotpSetUp(uri=uri)


@router.post("/v1/totp/enable")
def enable_totp(
    request: TotpEnableRequest,
    account_id: LoggedInAccountId,
    connection: DatabaseConnection,
) -> RecoveryCodes:
    was_on = bool(two_factor.list_methods(connection, account_id))

    if not two_factor.enable_totp(connection, account_id, request.code):
        raise HTTPException(422, "The code is wrong. Set up the authenticator app first.")

    if was_on:
        return RecoveryCodes(recovery_codes=[])

    return RecoveryCodes(recovery_codes=two_factor.create_recovery_codes(connection, account_id))


@router.post("/v1/totp/disable", status_code=204)
def disable_totp(
    request: PasswordRequest,
    account_id: LoggedInAccountId,
    connection: DatabaseConnection,
) -> None:
    require_password(connection, account_id, request.password)
    two_factor.disable_totp(connection, account_id)
    two_factor.delete_recovery_codes_if_off(connection, account_id)


@router.post("/v1/passkeys/register/start")
def start_passkey_registration(
    request: PasswordRequest,
    account_id: LoggedInAccountId,
    connection: DatabaseConnection,
) -> PasskeyOptions:
    require_password(connection, account_id, request.password)
    email = accounts.find_email(connection, account_id)
    return passkeys.start_registration(connection, account_id, email)


@router.post("/v1/passkeys/register/finish", status_code=201)
def finish_passkey_registration(
    request: PasskeyRegisterFinishRequest,
    account_id: LoggedInAccountId,
    connection: DatabaseConnection,
) -> RegisteredPasskey:
    was_on = bool(two_factor.list_methods(connection, account_id))
    passkey_id = passkeys.finish_registration(
        connection,
        account_id,
        request.name,
        request.credential,
    )

    if passkey_id is None:
        raise HTTPException(422, "The passkey does not match. Start the registration again.")

    recovery_codes = []

    if not was_on:
        recovery_codes = two_factor.create_recovery_codes(connection, account_id)

    return RegisteredPasskey(id=passkey_id, name=request.name, recovery_codes=recovery_codes)


@router.delete("/v1/passkeys/{passkey_id}", status_code=204)
def delete_passkey(
    passkey_id: UUID,
    request: PasswordRequest,
    account_id: LoggedInAccountId,
    connection: DatabaseConnection,
) -> None:
    require_password(connection, account_id, request.password)

    if not passkeys.delete_passkey(connection, account_id, passkey_id):
        raise HTTPException(404, "You have no passkey with this ID.")

    two_factor.delete_recovery_codes_if_off(connection, account_id)


@router.post("/v1/recovery_codes")
def replace_recovery_codes(
    request: PasswordRequest,
    account_id: LoggedInAccountId,
    connection: DatabaseConnection,
) -> RecoveryCodes:
    require_password(connection, account_id, request.password)

    if not two_factor.list_methods(connection, account_id):
        raise HTTPException(409, "Turn on two-factor authentication first.")

    return RecoveryCodes(recovery_codes=two_factor.create_recovery_codes(connection, account_id))
