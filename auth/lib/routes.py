from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, HTTPException, Response
from fastapi.responses import RedirectResponse
from psycopg import Connection
from psycopg.rows import DictRow

from mre_auth import accounts, agreements, app_logins, emails, passkeys, two_factor
from mre_auth.authentication import (
    SESSION_COOKIE,
    BearerToken,
    LoggedInAccountId,
)
from mre_auth.database import DatabaseConnection
from mre_auth.schemas import (
    Account,
    AgreementType,
    AppLogInCode,
    AppLogInFinishRequest,
    AppLogInStartRequest,
    ChangeEmailRequest,
    ChangePasswordRequest,
    CodeChallenge,
    CodeLogInRequest,
    ConfirmEmailRequest,
    CreatedSession,
    ForgotPasswordRequest,
    LogInRequest,
    LogInResult,
    Name,
    PasskeyLogInFinishRequest,
    PasskeyLogInStartRequest,
    PasskeyOptions,
    PasskeyRegisterFinishRequest,
    PasswordRequest,
    RecoveryCodes,
    RegisteredPasskey,
    ResendCodeRequest,
    ResetPasswordRequest,
    SignAgreementRequest,
    SignedAgreement,
    SignUpRequest,
    SignUpStatus,
    TotpEnableRequest,
    TotpSetUp,
)
from mre_auth.settings import require_setting
from mre_auth.two_factor import PendingLogin


router = APIRouter()


def limit_wrong_passwords(connection: Connection[DictRow], email: str) -> None:

    if accounts.has_too_many_wrong_passwords(connection, email):
        message = "Too many wrong passwords. Reset your password, or try again in an hour."
        raise HTTPException(429, message)


def require_password(connection: Connection[DictRow], account_id: UUID, password: str) -> None:
    """
    Refuse the request unless the password is right. Every change to how an
    account signs in asks for it, so a stolen session token cannot take over.
    """
    email = accounts.find_email(connection, account_id)
    limit_wrong_passwords(connection, email)

    if not accounts.check_password(connection, account_id, password):
        accounts.record_wrong_password(connection, email)
        raise HTTPException(403, "The password is wrong.")


def limit_sign_up_emails(connection: Connection[DictRow]) -> None:

    if emails.has_sent_most_sign_up_emails(connection):
        message = "Too many people signed up today. Try again tomorrow."
        raise HTTPException(429, message)


def require_pending_login(connection: Connection[DictRow], two_factor_token: str) -> PendingLogin:
    pending_login = two_factor.find_pending_login(connection, two_factor_token)

    if pending_login is None:
        raise HTTPException(401, "The login has expired. Log in again.")

    if two_factor.has_too_many_failures(connection, pending_login.account_id):
        raise HTTPException(429, "Too many wrong second steps. Try again in an hour.")

    return pending_login


def start_session(connection: Connection[DictRow], account_id: UUID, response: Response) -> str:
    """
    Create a session and return its token, which also goes into a cookie for
    browsers. The cookie is HttpOnly so page scripts cannot read it, and
    SameSite=Strict so other websites cannot make the browser send it.
    """
    session_token = accounts.create_session(connection, account_id)

    response.set_cookie(
        SESSION_COOKIE,
        session_token,
        max_age=int(accounts.SESSION_LIFETIME.total_seconds()),
        httponly=True,
        secure=True,
        samesite="strict",
    )
    return session_token


def finish_second_step(
    connection: Connection[DictRow],
    two_factor_token: str,
    account_id: UUID,
    is_right: bool,
    response: Response,
) -> CreatedSession:
    if not is_right:
        two_factor.record_failed_attempt(connection, two_factor_token, account_id)
        raise HTTPException(401, "The second step is wrong.")

    two_factor.end_pending_login(connection, two_factor_token)
    return CreatedSession(session_token=start_session(connection, account_id, response))


@router.get("/v1/signup")
def get_sign_up_status() -> SignUpStatus:
    return SignUpStatus(open=accounts.is_sign_up_open())


@router.post("/v1/signup", status_code=204)
def sign_up(request: SignUpRequest, connection: DatabaseConnection) -> None:

    if not accounts.is_sign_up_open():
        raise HTTPException(403, "Sign-up is closed.")

    limit_sign_up_emails(connection)
    account_id = accounts.sign_up(connection, request.email, request.password)

    if account_id is None:
        raise HTTPException(409, "This email already has an account.")

    emails.send_verification_code(connection, account_id, request.email.lower())


@router.post("/v1/login")
def log_in(
    request: LogInRequest,
    connection: DatabaseConnection,
    response: Response,
) -> LogInResult:
    limit_wrong_passwords(connection, request.email)
    account_id = accounts.find_account_by_password(connection, request.email, request.password)

    if account_id is None:
        accounts.record_wrong_password(connection, request.email)
        raise HTTPException(401, "The email or password is wrong.")

    if not accounts.is_email_verified(connection, account_id):
        raise HTTPException(403, "Confirm your email with the code we sent first.")

    methods = two_factor.list_methods(connection, account_id)

    if not methods:
        session_token = start_session(connection, account_id, response)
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
def log_in_with_totp(
    request: CodeLogInRequest,
    connection: DatabaseConnection,
    response: Response,
) -> CreatedSession:
    pending_login = require_pending_login(connection, request.two_factor_token)
    is_right = two_factor.check_totp_code(connection, pending_login.account_id, request.code)
    return finish_second_step(
        connection,
        request.two_factor_token,
        pending_login.account_id,
        is_right,
        response,
    )


@router.post("/v1/login/recovery_code")
def log_in_with_recovery_code(
    request: CodeLogInRequest,
    connection: DatabaseConnection,
    response: Response,
) -> CreatedSession:
    pending_login = require_pending_login(connection, request.two_factor_token)
    is_right = two_factor.use_recovery_code(connection, pending_login.account_id, request.code)
    return finish_second_step(
        connection,
        request.two_factor_token,
        pending_login.account_id,
        is_right,
        response,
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
    response: Response,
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
        response,
    )


@router.get("/v1/app_login")
def open_app_log_in(code_challenge: CodeChallenge, state: Name) -> RedirectResponse:
    """
    Send the browser to the website's page for logging in to an app, so that apps
    only need to know the address of the service.
    """
    query = urlencode({
        "code_challenge": code_challenge,
        "state": state,
    })
    return RedirectResponse(f"{require_setting('PASSKEY_ORIGIN')}/connect?{query}")


@router.get("/v1/app_account")
def open_account_page() -> RedirectResponse:
    """
    Send the browser to the website's page for changing the account.
    """
    return RedirectResponse(f"{require_setting('PASSKEY_ORIGIN')}/account")


@router.post("/v1/app_login/start")
def start_app_log_in(
    request: AppLogInStartRequest,
    account_id: LoggedInAccountId,
    connection: DatabaseConnection,
) -> AppLogInCode:
    code = app_logins.start_app_login(connection, account_id, request.code_challenge)
    return AppLogInCode(code=code)


@router.post("/v1/app_login/finish")
def finish_app_log_in(
    request: AppLogInFinishRequest,
    connection: DatabaseConnection,
) -> CreatedSession:
    account_id = app_logins.finish_app_login(connection, request.code, request.code_verifier)

    if account_id is None:
        raise HTTPException(401, "The login has expired. Log in again.")

    return CreatedSession(session_token=accounts.create_session(connection, account_id))


@router.post("/v1/logout", status_code=204)
def log_out(
    session_token: BearerToken,
    connection: DatabaseConnection,
    response: Response,
) -> None:
    """
    End the session if it still exists, and always clear the cookie, so a browser
    whose session already ended can still log out.
    """
    accounts.log_out(connection, session_token)
    response.delete_cookie(SESSION_COOKIE, httponly=True, secure=True, samesite="strict")


@router.get("/v1/account")
def get_account(account_id: LoggedInAccountId, connection: DatabaseConnection) -> Account:
    return Account(
        id=account_id,
        email=accounts.find_email(connection, account_id),
        is_admin=accounts.is_admin(connection, account_id),
        totp="totp" in two_factor.list_methods(connection, account_id),
        passkeys=passkeys.list_passkeys(connection, account_id),
        recovery_codes_left=two_factor.count_recovery_codes(connection, account_id),
    )


@router.delete("/v1/account", status_code=204)
def delete_account(
    request: PasswordRequest,
    account_id: LoggedInAccountId,
    connection: DatabaseConnection,
    background_tasks: BackgroundTasks,
) -> None:
    require_password(connection, account_id, request.password)
    accounts.delete_account(connection, account_id)
    background_tasks.add_task(accounts.tell_account_listener, "account.deleted")


@router.get("/v1/agreements")
def get_agreements(
    account_id: LoggedInAccountId,
    connection: DatabaseConnection,
) -> list[SignedAgreement]:
    signed = agreements.list_agreements(connection, account_id)
    return [SignedAgreement(**agreement) for agreement in signed]


@router.post("/v1/agreements", status_code=204)
def sign_agreement(
    request: SignAgreementRequest,
    account_id: LoggedInAccountId,
    connection: DatabaseConnection,
) -> None:
    agreements.sign_agreement(
        connection,
        account_id,
        request.type,
        request.version,
        request.app,
    )


@router.delete("/v1/agreements/{agreement_type}", status_code=204)
def withdraw_agreement(
    agreement_type: AgreementType,
    account_id: LoggedInAccountId,
    connection: DatabaseConnection,
) -> None:
    agreements.withdraw_agreement(connection, account_id, agreement_type)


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
    emails.request_password_reset(connection, request.email)


@router.post("/v1/password/reset", status_code=204)
def reset_password(
    request: ResetPasswordRequest,
    connection: DatabaseConnection,
    background_tasks: BackgroundTasks,
) -> None:
    result = emails.reset_password(
        connection,
        request.email,
        request.code,
        request.new_password,
    )

    if result == "wrong_code":
        raise HTTPException(401, "The code is wrong or has expired.")

    if result == "account_created":
        background_tasks.add_task(accounts.tell_account_listener, "account.created")


@router.post("/v1/email/change", status_code=204)
def change_email(
    request: ChangeEmailRequest,
    account_id: LoggedInAccountId,
    connection: DatabaseConnection,
) -> None:
    require_password(connection, account_id, request.password)

    result = emails.request_email_change(connection, account_id, request.new_email)

    if result == "email_taken":
        raise HTTPException(409, "This email already has an account.")

    if result == "too_soon":
        message = "Codes go out at most once a minute and 5 times a day. Try again later."
        raise HTTPException(429, message)


@router.post("/v1/email/resend", status_code=204)
def resend_code(request: ResendCodeRequest, connection: DatabaseConnection) -> None:
    limit_sign_up_emails(connection)
    emails.resend_verification_code(connection, request.email)


@router.post("/v1/email/confirm", status_code=204)
def confirm_email(
    request: ConfirmEmailRequest,
    connection: DatabaseConnection,
    background_tasks: BackgroundTasks,
) -> None:
    result = emails.confirm_email(connection, request.email, request.code)

    if result == "wrong_code":
        raise HTTPException(401, "The code is wrong or has expired.")

    if result == "email_taken":
        raise HTTPException(409, "This email already has an account.")

    if result == "account_created":
        background_tasks.add_task(accounts.tell_account_listener, "account.created")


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
    if not two_factor.enable_totp(connection, account_id, request.code):
        raise HTTPException(422, "The code is wrong. Set up the authenticator app first.")

    recovery_codes = two_factor.create_first_recovery_codes(connection, account_id)
    return RecoveryCodes(recovery_codes=recovery_codes)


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
    passkey_id = passkeys.finish_registration(
        connection,
        account_id,
        request.name,
        request.credential,
    )

    if passkey_id is None:
        raise HTTPException(422, "The passkey does not match. Start the registration again.")

    recovery_codes = two_factor.create_first_recovery_codes(connection, account_id)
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
