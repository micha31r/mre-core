import pytest, time
from conftest import PASSWORD, SoftwarePasskey
from pyotp import parse_uri
from pyotp.totp import TOTP


def turn_on_totp(client, session_token):
    response = client.send("POST", "/v1/totp/setup", session_token, json={"password": PASSWORD})
    totp = parse_uri(response.json()["uri"])
    assert isinstance(totp, TOTP)

    body = {"code": totp.now()}
    recovery_codes = client.send("POST", "/v1/totp/enable", session_token, json=body).json()
    return totp, recovery_codes["recovery_codes"]


def register_passkey(client, session_token, passkey):
    options_response = client.send(
        "POST",
        "/v1/passkeys/register/start",
        session_token,
        json={"password": PASSWORD},
    )
    body = {
        "name": "Phone",
        "credential": passkey.create(options_response.json()),
    }
    return client.send("POST", "/v1/passkeys/register/finish", session_token, json=body)


def start_log_in(client, email):
    result = client.log_in(email).json()
    assert result["session_token"] is None
    return result


def send_code(client, kind, two_factor_token, code):
    body = {
        "two_factor_token": two_factor_token,
        "code": code,
    }
    return client.send("POST", f"/v1/login/{kind}", json=body)


def log_in_with_passkey(client, two_factor_token, passkey):
    body = {"two_factor_token": two_factor_token}
    options = client.send("POST", "/v1/login/passkey/start", json=body).json()
    body["credential"] = passkey.get(options)
    return client.send("POST", "/v1/login/passkey/finish", json=body)


def test_the_authenticator_app_is_a_second_step(client, database):
    session_token = client.log_in_as_new_account("jason@example.com")
    totp, recovery_codes = turn_on_totp(client, session_token)
    assert len(recovery_codes) == 10

    result = start_log_in(client, "jason@example.com")
    assert result["two_factor_methods"] == ["totp"]
    two_factor_token = result["two_factor_token"]

    # The code from turning it on was used already, so the next one is needed.
    used_step = database.execute("SELECT totp_last_time_step FROM accounts").fetchone()[0]
    used_code = totp.generate_otp(used_step)
    assert send_code(client, "totp", two_factor_token, used_code).status_code == 401
    response = send_code(client, "totp", two_factor_token, totp.generate_otp(used_step + 1))
    assert client.is_logged_in(response.json()["session_token"])
    assert "session=" in response.headers["set-cookie"]

    # The finished login cannot be used again, even with another second step.
    response = send_code(client, "recovery_code", two_factor_token, recovery_codes[0])
    assert response.status_code == 401


def test_a_login_ends_after_five_wrong_codes(client):
    session_token = client.log_in_as_new_account("jason@example.com")
    totp, _ = turn_on_totp(client, session_token)
    two_factor_token = start_log_in(client, "jason@example.com")["two_factor_token"]

    for _ in range(5):
        assert send_code(client, "totp", two_factor_token, "000000").status_code == 401

    next_code = totp.generate_otp(totp.timecode(time.time()) + 1)
    response = send_code(client, "totp", two_factor_token, next_code)
    assert response.json()["detail"] == "The login has expired. Log in again."


def test_an_expired_login_is_refused(client, database):
    session_token = client.log_in_as_new_account("jason@example.com")
    _, recovery_codes = turn_on_totp(client, session_token)
    two_factor_token = start_log_in(client, "jason@example.com")["two_factor_token"]

    database.execute("UPDATE pending_logins SET expires_at = now()")
    response = send_code(client, "recovery_code", two_factor_token, recovery_codes[0])
    assert response.json()["detail"] == "The login has expired. Log in again."


def test_each_recovery_code_works_once(client):
    session_token = client.log_in_as_new_account("jason@example.com")
    _, recovery_codes = turn_on_totp(client, session_token)

    two_factor_token = start_log_in(client, "jason@example.com")["two_factor_token"]
    code = recovery_codes[0].upper().replace("-", " ")
    assert send_code(client, "recovery_code", two_factor_token, code).status_code == 200

    two_factor_token = start_log_in(client, "jason@example.com")["two_factor_token"]
    assert send_code(client, "recovery_code", two_factor_token, code).status_code == 401

    account = client.send("GET", "/v1/account", session_token).json()
    assert account["recovery_codes_left"] == 9


def test_a_passkey_is_a_second_step(client):
    session_token = client.log_in_as_new_account("jason@example.com")
    passkey = SoftwarePasskey()
    response = register_passkey(client, session_token, passkey)
    assert response.status_code == 201
    assert len(response.json()["recovery_codes"]) == 10

    result = start_log_in(client, "jason@example.com")
    assert result["two_factor_methods"] == ["passkey"]
    response = log_in_with_passkey(client, result["two_factor_token"], passkey)
    assert client.is_logged_in(response.json()["session_token"])

    # A second method keeps the recovery codes from the first.
    _, recovery_codes = turn_on_totp(client, session_token)
    assert recovery_codes == []
    assert start_log_in(client, "jason@example.com")["two_factor_methods"] == ["totp", "passkey"]


def test_a_new_method_replaces_used_up_recovery_codes(client, database):
    session_token = client.log_in_as_new_account("jason@example.com")
    turn_on_totp(client, session_token)

    database.execute("DELETE FROM recovery_codes")
    response = register_passkey(client, session_token, SoftwarePasskey())
    assert len(response.json()["recovery_codes"]) == 10


def test_only_the_accounts_own_passkey_works(client):
    alice_token = client.log_in_as_new_account("alice@example.com")
    bob_token = client.log_in_as_new_account("bob@example.com")
    alice_passkey = SoftwarePasskey()
    bob_passkey = SoftwarePasskey()
    register_passkey(client, alice_token, alice_passkey)
    register_passkey(client, bob_token, bob_passkey)

    two_factor_token = start_log_in(client, "alice@example.com")["two_factor_token"]
    assert log_in_with_passkey(client, two_factor_token, bob_passkey).status_code == 401
    assert log_in_with_passkey(client, two_factor_token, alice_passkey).status_code == 200


def test_a_passkey_from_another_website_is_refused(client):
    session_token = client.log_in_as_new_account("jason@example.com")
    passkey = SoftwarePasskey(origin="https://example.net")
    assert register_passkey(client, session_token, passkey).status_code == 422


def test_turning_off_every_method_turns_off_two_factor(client, database):
    session_token = client.log_in_as_new_account("jason@example.com")
    turn_on_totp(client, session_token)
    passkey_id = register_passkey(client, session_token, SoftwarePasskey()).json()["id"]

    wrong_password = {"password": "wrong password"}
    response = client.send("POST", "/v1/totp/disable", session_token, json=wrong_password)
    assert response.status_code == 403

    client.send("POST", "/v1/totp/disable", session_token, json={"password": PASSWORD})
    path = f"/v1/passkeys/{passkey_id}"
    response = client.send("DELETE", path, session_token, json={"password": PASSWORD})
    assert response.status_code == 204

    account = client.send("GET", "/v1/account", session_token).json()
    account_id = database.execute("SELECT id FROM accounts").fetchone()[0]
    expected_account = {
        "id": str(account_id),
        "email": "jason@example.com",
        "is_admin": False,
        "totp": False,
        "passkeys": [],
        "recovery_codes_left": 0,
    }
    assert account == expected_account
    assert client.log_in("jason@example.com").json()["session_token"] is not None


@pytest.mark.parametrize(
    "path",
    [
        "/v1/totp/setup",
        "/v1/passkeys/register/start",
        "/v1/recovery_codes",
    ],
)
def test_sign_in_changes_need_the_password(client, path):
    session_token = client.log_in_as_new_account("jason@example.com")
    response = client.send("POST", path, session_token, json={"password": "wrong password"})
    assert response.status_code == 403


def test_a_missing_setting_is_named(client, monkeypatch):
    monkeypatch.delenv("PASSKEY_RP_ID")
    session_token = client.log_in_as_new_account("jason@example.com")
    body = {"password": PASSWORD}
    response = client.send("POST", "/v1/passkeys/register/start", session_token, json=body)
    assert response.status_code == 503
    assert "PASSKEY_RP_ID" in response.json()["detail"]


def test_wrong_second_steps_are_limited_across_logins(client):
    session_token = client.log_in_as_new_account("jason@example.com")
    totp, _ = turn_on_totp(client, session_token)

    # Two logins with five wrong codes each use up the account's ten an hour.
    for _ in range(2):
        two_factor_token = start_log_in(client, "jason@example.com")["two_factor_token"]

        for _ in range(5):
            send_code(client, "totp", two_factor_token, "000000")

    two_factor_token = start_log_in(client, "jason@example.com")["two_factor_token"]
    next_code = totp.generate_otp(totp.timecode(time.time()) + 1)
    response = send_code(client, "totp", two_factor_token, next_code)
    assert response.status_code == 429

