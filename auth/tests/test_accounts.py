from conftest import PASSWORD, read_code


def test_a_session_lasts_until_log_out(client):
    client.create_account("jason@example.com")
    first_token = client.log_in("jason@example.com", PASSWORD).json()["session_token"]
    second_token = client.log_in("jason@example.com", PASSWORD).json()["session_token"]

    account_id = client.send("GET", "/account_id", first_token).json()
    assert client.send("GET", "/account_id", second_token).json() == account_id

    assert client.send("POST", "/v1/logout", first_token).status_code == 204
    assert client.send("GET", "/account_id", first_token).status_code == 401
    assert client.send("GET", "/account_id", second_token).status_code == 200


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
