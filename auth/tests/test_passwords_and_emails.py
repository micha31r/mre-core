from conftest import PASSWORD, read_code


NEW_PASSWORD = "another long password"


def test_a_forgotten_password_can_be_reset(client, sent_emails):
    old_session = client.log_in_as_new_account("jason@example.com")
    response = client.send("POST", "/v1/password/forgot", json={"email": "Jason@example.com"})
    assert response.status_code == 204
    assert sent_emails[-1][0] == "jason@example.com"

    body = {
        "token": read_code(sent_emails),
        "new_password": NEW_PASSWORD,
    }
    assert client.send("POST", "/v1/password/reset", json=body).status_code == 204
    assert client.send("POST", "/v1/password/reset", json=body).status_code == 401

    assert not client.is_logged_in(old_session)
    assert client.log_in("jason@example.com").status_code == 401
    assert client.log_in("jason@example.com", NEW_PASSWORD).status_code == 200


def test_reset_emails_go_only_to_accounts_and_not_too_often(client, sent_emails):
    client.create_account("jason@example.com")

    for email in ("alice@example.com", "jason@example.com", "jason@example.com"):
        response = client.send("POST", "/v1/password/forgot", json={"email": email})
        assert response.status_code == 204

    reset_emails = [email for email in sent_emails if email[1].startswith("Reset")]
    assert [email[0] for email in reset_emails] == ["jason@example.com"]


def test_a_reset_also_confirms_the_email(client, sent_emails):
    client.sign_up("jason@example.com")
    client.send("POST", "/v1/password/forgot", json={"email": "jason@example.com"})

    body = {
        "token": read_code(sent_emails),
        "new_password": NEW_PASSWORD,
    }
    client.send("POST", "/v1/password/reset", json=body)
    assert client.log_in("jason@example.com", NEW_PASSWORD).status_code == 200


def test_a_password_change_ends_the_other_sessions(client):
    first_session = client.log_in_as_new_account("jason@example.com")
    second_session = client.log_in("jason@example.com").json()["session_token"]

    wrong_body = {
        "password": "wrong password",
        "new_password": NEW_PASSWORD,
    }
    response = client.send("POST", "/v1/password/change", first_session, json=wrong_body)
    assert response.status_code == 403

    body = {
        "password": PASSWORD,
        "new_password": NEW_PASSWORD,
    }
    response = client.send("POST", "/v1/password/change", first_session, json=body)
    assert response.status_code == 204

    assert client.is_logged_in(first_session)
    assert not client.is_logged_in(second_session)
    assert client.log_in("jason@example.com", NEW_PASSWORD).status_code == 200


def test_a_new_email_is_confirmed_before_it_is_used(client, sent_emails):
    session_token = client.log_in_as_new_account("jason@example.com")
    client.sign_up("alice@example.com")

    taken = {
        "password": PASSWORD,
        "new_email": "alice@example.com",
    }
    assert client.send("POST", "/v1/email/change", session_token, json=taken).status_code == 409

    body = {
        "password": PASSWORD,
        "new_email": "Jason@example.net",
    }
    assert client.send("POST", "/v1/email/change", session_token, json=body).status_code == 204
    assert sent_emails[-1][0] == "jason@example.net"
    assert client.log_in("jason@example.com").status_code == 200

    confirmation = {"token": read_code(sent_emails)}
    assert client.send("POST", "/v1/email/confirm", json=confirmation).status_code == 204
    assert client.log_in("jason@example.com").status_code == 401
    assert client.log_in("jason@example.net").status_code == 200


def test_an_email_code_is_only_for_its_purpose(client, sent_emails):
    client.sign_up("jason@example.com")
    client.send("POST", "/v1/password/forgot", json={"email": "jason@example.com"})

    confirmation = {"token": read_code(sent_emails)}
    assert client.send("POST", "/v1/email/confirm", json=confirmation).status_code == 401
