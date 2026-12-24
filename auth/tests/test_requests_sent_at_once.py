from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from conftest import read_code
from test_two_factor import start_log_in, turn_on_totp


REQUESTS = 15


def send_at_once(client, path, body):
    """
    Return the statuses of many copies of one request that start together.
    """
    barrier = Barrier(REQUESTS)

    def send(_):
        barrier.wait()
        return client.send("POST", path, json=body).status_code

    with ThreadPoolExecutor(REQUESTS) as executor:
        return list(executor.map(send, range(REQUESTS)))


def test_a_login_checks_five_guesses(client, database):
    session_token = client.log_in_as_new_account("jason@example.com")
    turn_on_totp(client, session_token)
    guess = {
        "two_factor_token": start_log_in(client, "jason@example.com")["two_factor_token"],
        "code": "000000",
    }
    assert set(send_at_once(client, "/v1/login/totp", guess)) == {401}

    failures = database.execute("SELECT count(*) FROM second_step_failures").fetchone()[0]
    assert failures == 5


def test_one_reset_email_goes_out(client, sent_emails):
    client.create_account("jason@example.com")
    sent_emails.clear()

    statuses = send_at_once(client, "/v1/password/forgot", {"email": "jason@example.com"})
    assert set(statuses) == {204}
    assert len(sent_emails) == 1


def test_an_email_code_checks_five_guesses(client, sent_emails, database):
    client.sign_up("jason@example.com")
    wrong_code = f"{(int(read_code(sent_emails)) + 1) % 1_000_000:06d}"
    guess = {
        "email": "jason@example.com",
        "code": wrong_code,
    }
    assert set(send_at_once(client, "/v1/email/confirm", guess)) == {401}

    failed_attempts = database.execute("SELECT failed_attempts FROM email_codes").fetchone()[0]
    assert failed_attempts == 5


def test_an_email_code_works_once(client, sent_emails):
    client.sign_up("jason@example.com")
    confirmation = {
        "email": "jason@example.com",
        "code": read_code(sent_emails),
    }
    statuses = send_at_once(client, "/v1/email/confirm", confirmation)
    assert statuses.count(204) == 1
