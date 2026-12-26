from urllib.parse import parse_qs, urlsplit


# The example from RFC 7636, which defines how a challenge is made from a verifier.
VERIFIER = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
CHALLENGE = "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"


def start_app_login(client, session_token, challenge=CHALLENGE):
    body = {"code_challenge": challenge}
    return client.send("POST", "/v1/app_login/start", session_token, json=body)


def finish_app_login(client, code, verifier=VERIFIER):
    body = {
        "code": code,
        "code_verifier": verifier,
    }
    return client.send("POST", "/v1/app_login/finish", json=body)


def test_an_app_logs_in_through_the_browser(client):
    browser_token = client.log_in_as_new_account("jason@example.com")
    code = start_app_login(client, browser_token).json()["code"]

    response = finish_app_login(client, code)
    app_token = response.json()["session_token"]
    assert client.is_logged_in(app_token)
    assert "set-cookie" not in response.headers

    # The app and the browser log out on their own.
    client.send("POST", "/v1/logout", browser_token)
    assert client.is_logged_in(app_token)
    assert finish_app_login(client, code).status_code == 401


def test_only_the_app_that_asked_can_use_the_code(client):
    session_token = client.log_in_as_new_account("jason@example.com")
    code = start_app_login(client, session_token).json()["code"]

    assert finish_app_login(client, code, "another verifier").status_code == 401
    assert finish_app_login(client, "another code").status_code == 401
    assert finish_app_login(client, code).status_code == 200


def test_an_app_login_expires(client, database):
    session_token = client.log_in_as_new_account("jason@example.com")
    code = start_app_login(client, session_token).json()["code"]

    database.execute("UPDATE app_logins SET expires_at = now()")
    assert finish_app_login(client, code).status_code == 401


def test_a_new_password_cancels_an_app_login(client):
    session_token = client.log_in_as_new_account("jason@example.com")
    code = start_app_login(client, session_token).json()["code"]

    body = {
        "password": "a long password",
        "new_password": "another long password",
    }
    client.send("POST", "/v1/password/change", session_token, json=body)
    assert finish_app_login(client, code).status_code == 401


def test_starting_needs_a_session_and_a_full_challenge(client):
    assert start_app_login(client, "wrong token").status_code == 401

    session_token = client.log_in_as_new_account("jason@example.com")
    assert start_app_login(client, session_token, "short").status_code == 422


def test_the_browser_is_sent_to_the_website(client):
    query = {
        "code_challenge": CHALLENGE,
        "state": "a&b=c",
    }
    response = client.send("GET", "/v1/app_login", params=query, follow_redirects=False)
    address = urlsplit(response.headers["location"])

    assert response.status_code == 307
    assert f"{address.scheme}://{address.netloc}{address.path}" == "https://example.com/connect"
    assert parse_qs(address.query) == {
        "code_challenge": [CHALLENGE],
        "state": ["a&b=c"],
    }


def test_an_app_opens_the_account_page(client):
    response = client.send("GET", "/v1/app_account", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "https://example.com/account"
