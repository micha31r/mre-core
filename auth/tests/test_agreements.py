TERMS = {
    "type": "terms",
    "version": "2026-12-27",
    "app": "Website",
}


def list_agreements(client, session_token):
    agreements = client.send("GET", "/v1/agreements", session_token).json()
    return [(agreement["type"], agreement["version"]) for agreement in agreements]


def test_each_version_of_an_agreement_is_signed_once(client, database):
    session_token = client.log_in_as_new_account("jason@example.com")
    other_token = client.log_in_as_new_account("alice@example.com")

    for agreement in [TERMS, TERMS, TERMS | {"version": "2027-01-01"}, TERMS | {"type": "privacy"}]:
        response = client.send("POST", "/v1/agreements", session_token, json=agreement)
        assert response.status_code == 204

    assert list_agreements(client, session_token) == [
        ("terms", "2026-12-27"),
        ("terms", "2027-01-01"),
        ("privacy", "2026-12-27"),
    ]
    assert list_agreements(client, other_token) == []


def test_a_withdrawn_agreement_stays_on_record(client, database):
    session_token = client.log_in_as_new_account("jason@example.com")
    other_token = client.log_in_as_new_account("alice@example.com")
    client.send("POST", "/v1/agreements", session_token, json=TERMS)
    client.send("POST", "/v1/agreements", other_token, json=TERMS)

    assert client.send("DELETE", "/v1/agreements/terms", session_token).status_code == 204
    assert list_agreements(client, session_token) == []
    assert list_agreements(client, other_token) == [("terms", "2026-12-27")]

    client.send("POST", "/v1/agreements", session_token, json=TERMS)
    assert list_agreements(client, session_token) == [("terms", "2026-12-27")]

    record = database.execute(
        """
        SELECT version, app, withdrawn_at IS NOT NULL
        FROM signed_user_agreements
        JOIN accounts ON accounts.id = account_id
        WHERE email = 'jason@example.com'
        ORDER BY signed_at
        """
    ).fetchall()
    assert record == [("2026-12-27", "Website", True), ("2026-12-27", "Website", False)]


def test_agreements_need_an_account(client, database):
    assert client.send("GET", "/v1/agreements").status_code == 401
    assert client.send("POST", "/v1/agreements", json=TERMS).status_code == 401
    assert client.send("DELETE", "/v1/agreements/terms").status_code == 401
