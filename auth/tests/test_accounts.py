from conftest import PASSWORD, app, read_code
from fastapi.testclient import TestClient
import mre_auth.accounts


def test_a_session_lasts_until_log_out(client):
    client.create_account("jason@example.com")
    first_token = client.log_in("jason@example.com", PASSWORD).json()["session_token"]
    second_token = client.log_in("jason@example.com", PASSWORD).json()["session_token"]

    account_id = client.send("GET", "/account_id", first_token).json()
    assert client.send("GET", "/account_id", second_token).json() == account_id

    assert client.send("POST", "/v1/logout", first_token).status_code == 204
    assert client.send("GET", "/account_id", first_token).status_code == 401
    assert client.send("GET", "/account_id", second_token).status_code == 200


def test_an_account_is_deleted_with_its_password(client, database):
    client.create_account("alice@example.com")
    session_token = client.log_in_as_new_account("jason@example.com")
    other_token = client.log_in("jason@example.com").json()["session_token"]

    def delete_account(password):
        return client.send("DELETE", "/v1/account", session_token, json={"password": password})

    assert delete_account("wrong").status_code == 403
    assert client.is_logged_in(session_token)

    assert delete_account(PASSWORD).status_code == 204
    assert not client.is_logged_in(session_token)
    assert not client.is_logged_in(other_token)
    assert client.log_in("jason@example.com").status_code == 401
    assert client.log_in("alice@example.com").status_code == 200

    # The email can sign up again, as a new account.
    client.create_account("jason@example.com")
    assert client.log_in("jason@example.com").status_code == 200


def test_an_expired_session_is_refused(client, database):
    client.create_account("jason@example.com")
    session_token = client.log_in("jason@example.com", PASSWORD).json()["session_token"]

    database.execute("UPDATE sessions SET expires_at = now()")
    assert client.send("GET", "/account_id", session_token).status_code == 401


def test_each_session_opens_its_own_account(client):
    client.create_account("alice@example.com")
    client.create_account("bob@example.com")
    alice_token = client.log_in("alice@example.com", PASSWORD).json()["session_token"]
    bob_token = client.log_in("bob@example.com", PASSWORD).json()["session_token"]

    alice_id = client.send("GET", "/account_id", alice_token).json()
    assert client.send("GET", "/account_id", bob_token).json() != alice_id


def test_an_account_logs_in_once_its_email_is_confirmed(client, sent_emails):
    assert client.sign_up("jason@example.com").status_code == 204
    assert sent_emails[-1][0] == "jason@example.com"
    assert client.log_in("jason@example.com").status_code == 403

    confirmation = {
        "email": "jason@example.com",
        "code": read_code(sent_emails),
    }
    assert client.send("POST", "/v1/email/confirm", json=confirmation).status_code == 204
    assert client.send("POST", "/v1/email/confirm", json=confirmation).status_code == 401
    assert client.log_in("jason@example.com").status_code == 200


def test_the_owner_of_an_email_can_take_back_an_unconfirmed_account(client, database):
    client.sign_up("jason@example.com", "someone else's password")

    # A minute later, the owner signs up with the same email.
    database.execute("UPDATE email_codes SET created_at = now() - interval '2 minutes'")
    client.create_account("jason@example.com")

    assert client.log_in("jason@example.com").status_code == 200
    assert client.log_in("jason@example.com", "someone else's password").status_code == 401


def test_sign_up_can_be_closed(client, monkeypatch):
    client.create_account("jason@example.com")
    assert client.send("GET", "/v1/signup").json() == {"open": True}
    monkeypatch.setenv("SIGN_UP", "closed")
    assert client.send("GET", "/v1/signup").json() == {"open": False}

    response = client.sign_up("alice@example.com")
    assert response.status_code == 403
    assert response.json() == {"detail": "Sign-up is closed."}
    assert client.log_in("jason@example.com").status_code == 200

    # Any value other than "open" closes sign-up, so a typo cannot leave it open.
    monkeypatch.setenv("SIGN_UP", "close")
    assert client.sign_up("alice@example.com").status_code == 403

    monkeypatch.setenv("SIGN_UP", "open")
    assert client.sign_up("alice@example.com").status_code == 204


def test_one_email_has_one_account(client):
    client.create_account("jason@example.com")
    assert client.sign_up("Jason@Example.com", "another password").status_code == 409
    assert client.log_in("JASON@example.com", PASSWORD).status_code == 200


def test_a_failed_log_in_does_not_show_which_emails_exist(client):
    client.create_account("jason@example.com")
    wrong_password = client.log_in("jason@example.com", "wrong password")
    unknown_email = client.log_in("alice@example.com", PASSWORD)

    assert wrong_password.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


def test_wrong_passwords_are_limited(client, sent_emails, monkeypatch):
    monkeypatch.setattr(mre_auth.accounts, "MOST_WRONG_PASSWORDS_PER_HOUR", 5)
    session_token = client.log_in_as_new_account("jason@example.com")
    client.create_account("alice@example.com")

    # Emails without an account get the same answers.
    for email in ("Jason@example.com", "nobody@example.com"):
        statuses = [client.log_in(email, "wrong password").status_code for _ in range(6)]
        assert statuses == [401] * 5 + [429]

    # The limit also covers guessing with a stolen session.
    body = {"password": PASSWORD}
    assert client.send("POST", "/v1/totp/setup", session_token, json=body).status_code == 429
    assert client.log_in("alice@example.com").status_code == 200

    # A reset lets the owner back in.
    client.send("POST", "/v1/password/forgot", json={"email": "jason@example.com"})
    reset = {
        "email": "jason@example.com",
        "code": read_code(sent_emails),
        "new_password": PASSWORD,
    }
    assert client.send("POST", "/v1/password/reset", json=reset).status_code == 204
    assert client.log_in("jason@example.com").status_code == 200


def test_passwords_and_tokens_are_not_stored(client, database):
    client.create_account("jason@example.com")
    session_token = client.log_in("jason@example.com", PASSWORD).json()["session_token"]

    accounts = database.execute("SELECT accounts::text FROM accounts").fetchall()
    sessions = database.execute("SELECT * FROM sessions").fetchall()
    assert PASSWORD not in str(accounts)
    assert session_token not in str(sessions)


def test_bad_input_is_refused_without_repeating_it(client):
    response = client.sign_up("jason@example.com", "too short")
    assert response.status_code == 422
    assert "too short" not in response.text


def test_only_accounts_marked_in_the_database_are_admins(client, database):
    admin_token = client.log_in_as_new_account("admin@example.com")
    user_token = client.log_in_as_new_account("jason@example.com")
    assert client.send("GET", "/admin_only", admin_token).status_code == 403

    database.execute("UPDATE accounts SET is_admin = true WHERE email = 'admin@example.com'")
    assert client.send("GET", "/admin_only", admin_token).status_code == 200
    assert client.send("GET", "/admin_only", user_token).status_code == 403
    assert client.send("GET", "/v1/account", admin_token).json()["is_admin"] is True
    assert client.send("GET", "/v1/account", user_token).json()["is_admin"] is False


def test_signing_up_again_clears_an_unconfirmed_admin(client, database):
    client.sign_up("admin@example.com", "someone else's password")
    database.execute("UPDATE accounts SET is_admin = true")
    database.execute("UPDATE email_codes SET created_at = now() - interval '2 minutes'")

    client.create_account("admin@example.com")
    assert database.execute("SELECT is_admin FROM accounts").fetchone()[0] is False


def test_browsers_stay_logged_in_with_a_cookie(client):
    client.create_account("jason@example.com")
    browser = TestClient(app, base_url="https://testserver")
    credentials = {
        "email": "jason@example.com",
        "password": PASSWORD,
    }
    response = browser.post("/v1/login", json=credentials)

    cookie_header = response.headers["set-cookie"].lower()
    assert "session=" in cookie_header
    assert "httponly" in cookie_header
    assert "secure" in cookie_header
    assert "samesite=strict" in cookie_header

    # The browser sends the cookie on its own, with no Authorization header.
    assert browser.get("/account_id").status_code == 200

    # It also does for a page on a sibling subdomain, which is refused.
    sibling = {"Sec-Fetch-Site": "same-site"}
    assert browser.get("/account_id", headers=sibling).status_code == 403
    website = {"Sec-Fetch-Site": "same-origin"}
    assert browser.get("/account_id", headers=website).status_code == 200

    assert browser.post("/v1/logout").status_code == 204
    assert browser.get("/account_id").status_code == 401


def test_logging_out_clears_the_cookie_even_after_the_session_ended(client, database):
    client.create_account("jason@example.com")
    browser = TestClient(app, base_url="https://testserver")
    credentials = {
        "email": "jason@example.com",
        "password": PASSWORD,
    }
    browser.post("/v1/login", json=credentials)
    assert "__Host-session" in browser.cookies

    database.execute("DELETE FROM sessions")
    assert browser.post("/v1/logout").status_code == 204
    assert "__Host-session" not in browser.cookies



def test_created_and_deleted_accounts_are_announced_once(client, sent_emails, monkeypatch):
    events = []
    monkeypatch.setattr(mre_auth.accounts, "_account_listener", events.append)

    client.sign_up("jason@example.com")
    assert events == []

    # The reset confirms the account, so its first code no longer creates one.
    confirmation = {"email": "jason@example.com", "code": read_code(sent_emails)}
    client.send("POST", "/v1/password/forgot", json={"email": "jason@example.com"})
    reset = {"email": "jason@example.com", "code": read_code(sent_emails)}
    client.send("POST", "/v1/password/reset", json=reset | {"new_password": PASSWORD})
    client.send("POST", "/v1/email/confirm", json=confirmation)
    assert events == ["account.created"]

    client.create_account("alice@example.com")
    assert events == ["account.created"] * 2

    session_token = client.log_in("alice@example.com").json()["session_token"]
    wrong = client.send("DELETE", "/v1/account", session_token, json={"password": "wrong"})
    assert wrong.status_code == 403
    client.send("DELETE", "/v1/account", session_token, json={"password": PASSWORD})
    assert events == ["account.created", "account.created", "account.deleted"]
