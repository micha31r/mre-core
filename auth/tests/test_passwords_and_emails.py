import pytest
from conftest import PASSWORD, read_code
from mre_auth import emails


NEW_PASSWORD = "another long password"


def test_a_forgotten_password_can_be_reset(client, sent_emails):
    old_session = client.log_in_as_new_account("jason@example.com")
    response = client.send("POST", "/v1/password/forgot", json={"email": "Jason@example.com"})
    assert response.status_code == 204
    assert sent_emails[-1][0] == "jason@example.com"

    body = {
        "email": "jason@example.com",
        "code": read_code(sent_emails),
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
        "email": "jason@example.com",
        "code": read_code(sent_emails),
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

    confirmation = {
        "email": "jason@example.net",
        "code": read_code(sent_emails),
    }
    assert client.send("POST", "/v1/email/confirm", json=confirmation).status_code == 204
    assert client.log_in("jason@example.com").status_code == 401
    assert client.log_in("jason@example.net").status_code == 200


def test_an_email_code_is_only_for_its_purpose(client, sent_emails):
    client.sign_up("jason@example.com")
    client.send("POST", "/v1/password/forgot", json={"email": "jason@example.com"})

    confirmation = {
        "email": "jason@example.com",
        "code": read_code(sent_emails),
    }
    assert client.send("POST", "/v1/email/confirm", json=confirmation).status_code == 401


def test_a_service_can_write_its_own_emails(client, sent_emails):
    def write_email(purpose, code):
        return emails.Email(subject=f"Notes: {purpose}", text=f"Hello\n\n{code}\n\nThanks")

    emails.set_email_writer(write_email)
    client.create_account("jason@example.com")

    assert sent_emails[-1][1] == "Notes: email_verification"
    assert client.log_in("jason@example.com").status_code == 200


def test_a_failed_email_cancels_the_sign_up(client, database):
    def fail_to_send(to_address, subject, text):
        raise emails.EmailNotSentError("The provider is down.")

    emails.set_email_sender(fail_to_send)
    assert client.sign_up("jason@example.com").status_code == 502
    assert database.execute("SELECT count(*) FROM accounts").fetchone()[0] == 0


def test_smtp_errors_become_email_not_sent_errors(monkeypatch):
    monkeypatch.setenv("EMAIL_FROM", "Notes <hi@example.com>")
    monkeypatch.setenv("SMTP_HOST", "127.0.0.1")
    monkeypatch.setenv("SMTP_PORT", "1")
    monkeypatch.setenv("SMTP_USERNAME", "user")
    monkeypatch.setenv("SMTP_PASSWORD", "password")

    with pytest.raises(emails.EmailNotSentError):
        emails.send_email_with_smtp("jason@example.com", "Subject", "Text")


def test_confirmation_codes_are_six_digits_and_need_the_right_email(client, sent_emails):
    client.sign_up("jason@example.com")
    client.sign_up("alice@example.com")
    code = read_code(sent_emails)
    assert len(code) == 6 and code.isdigit()

    wrong_email = {
        "email": "jason@example.com",
        "code": code,
    }
    assert client.send("POST", "/v1/email/confirm", json=wrong_email).status_code == 401

    right_email = {
        "email": "alice@example.com",
        "code": code,
    }
    assert client.send("POST", "/v1/email/confirm", json=right_email).status_code == 204


def test_a_code_stops_working_after_five_wrong_tries(client, sent_emails):
    client.sign_up("jason@example.com")
    code = read_code(sent_emails)
    wrong_code = f"{(int(code) + 1) % 1_000_000:06d}"

    for _ in range(5):
        guess = {
            "email": "jason@example.com",
            "code": wrong_code,
        }
        assert client.send("POST", "/v1/email/confirm", json=guess).status_code == 401

    right_code = {
        "email": "jason@example.com",
        "code": code,
    }
    assert client.send("POST", "/v1/email/confirm", json=right_code).status_code == 401


def test_an_expired_code_is_refused(client, sent_emails, database):
    client.sign_up("jason@example.com")
    database.execute("UPDATE email_codes SET expires_at = now()")

    confirmation = {
        "email": "jason@example.com",
        "code": read_code(sent_emails),
    }
    assert client.send("POST", "/v1/email/confirm", json=confirmation).status_code == 401


def test_an_account_gets_five_reset_codes_a_day(client, sent_emails, database):
    client.create_account("jason@example.com")

    for _ in range(7):
        client.send("POST", "/v1/password/forgot", json={"email": "jason@example.com"})

        # Lets the next request pass the once-a-minute limit.
        database.execute("UPDATE email_codes SET created_at = now() - interval '2 minutes'")

    reset_emails = [email for email in sent_emails if email[1].startswith("Reset")]
    assert len(reset_emails) == 5


def test_nobody_can_block_a_password_reset(client, sent_emails, database):
    client.create_account("jason@example.com")

    # Someone uses up the owner's codes for the day and guesses at the last one.
    for _ in range(6):
        client.send("POST", "/v1/password/forgot", json={"email": "jason@example.com"})
        database.execute("UPDATE email_codes SET created_at = now() - interval '2 minutes'")

    body = {
        "email": "jason@example.com",
        "code": "000000",
        "new_password": NEW_PASSWORD,
    }

    for _ in range(10):
        assert client.send("POST", "/v1/password/reset", json=body).status_code == 401

    # The newest code in the owner's inbox still works, however they type it.
    body["code"] = read_code(sent_emails).replace("-", " ").upper()
    assert client.send("POST", "/v1/password/reset", json=body).status_code == 204


def test_sign_up_emails_are_limited(client, sent_emails, monkeypatch):
    monkeypatch.setenv("DAILY_SIGN_UP_EMAILS", "2")
    client.create_account("jason@example.com")
    client.sign_up("alice@example.com")

    assert client.sign_up("bob@example.com").status_code == 429
    resend = {"email": "alice@example.com"}
    assert client.send("POST", "/v1/email/resend", json=resend).status_code == 429

    # Existing accounts can still reset their password.
    client.send("POST", "/v1/password/forgot", json={"email": "jason@example.com"})
    assert len(sent_emails) == 3


def test_a_new_confirmation_code_can_be_requested(client, sent_emails, database):
    client.sign_up("jason@example.com")
    database.execute("UPDATE email_codes SET created_at = now() - interval '2 minutes'")

    for email in ("jason@example.com", "nobody@example.com"):
        response = client.send("POST", "/v1/email/resend", json={"email": email})
        assert response.status_code == 204

    assert len(sent_emails) == 2
    confirmation = {
        "email": "jason@example.com",
        "code": read_code(sent_emails),
    }
    assert client.send("POST", "/v1/email/confirm", json=confirmation).status_code == 204

    # A confirmed account gets no more confirmation codes.
    database.execute("UPDATE email_codes SET created_at = now() - interval '2 minutes'")
    client.send("POST", "/v1/email/resend", json={"email": "jason@example.com"})
    assert len(sent_emails) == 2


def test_email_change_codes_are_limited(client, sent_emails):
    session_token = client.log_in_as_new_account("jason@example.com")
    body = {
        "password": PASSWORD,
        "new_email": "jason@example.net",
    }
    assert client.send("POST", "/v1/email/change", session_token, json=body).status_code == 204
    assert client.send("POST", "/v1/email/change", session_token, json=body).status_code == 429

