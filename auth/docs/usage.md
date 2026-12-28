# Usage

## Adding it to a service

Install the library from this repo, the same way as the encryption library:

```bash
pip install \
  "git+https://github.com/micha31r/mre-core@v0.2.0#subdirectory=auth"
```

With uv, add it to the app's `pyproject.toml` instead:

```toml
[project]
dependencies = ["mre-auth"]

[tool.uv.sources.mre-auth]
git = "https://github.com/micha31r/mre-core"
subdirectory = "auth"
tag = "v0.2.0"
```

Add the account requests and the error response to its app:

```python
from mre_auth.errors import report_bad_input
from mre_auth.routes import router as auth_router
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError


app = FastAPI(title="Notes")

app.exception_handler(RequestValidationError)(report_bad_input)

app.include_router(auth_router)
```

Create its tables before the app's own, and set `DATABASE_URL`. The library
comes with the files that create them:

```bash
python -m mre_auth.print_tables | psql "$DATABASE_URL"
```

## Settings

Set only the settings of the features the service uses. A request that needs a
missing one returns a `503` that names it.

| Environment variable   | What it is for                                      |
| ---------------------- | --------------------------------------------------- |
| `DATABASE_URL`         | The Postgres database, always needed                |
| `APP_NAME`             | The name in emails, authenticator apps and passkeys |
| `EMAIL_FROM`           | The sender, such as `Notes <hi@example.com>`        |
| `SMTP_HOST`            | The email provider's SMTP server                    |
| `SMTP_PORT`            | Its port, usually `587`                             |
| `SMTP_USERNAME`        | The login for the SMTP server                       |
| `SMTP_PASSWORD`        | The password or API key for the SMTP server         |
| `PASSKEY_RP_ID`        | The website's domain, such as `example.com`         |
| `PASSKEY_ORIGIN`       | Its address, such as `https://example.com`          |
| `SIGN_UP`              | `open`, the default, or `closed`                    |
| `DAILY_SIGN_UP_EMAILS` | Confirmation emails a day, `100` by default         |

Signing up, password resets and email changes need the email settings and
`APP_NAME`, unless the app [sends emails another
way](#sending-emails-another-way). Passkeys need the passkey settings, logging
in to an app needs `PASSKEY_ORIGIN`, and the authenticator app needs `APP_NAME`.
Any provider with SMTP works, such as Resend, Postmark or Amazon SES.

To try the emails before you have a domain, set `EMAIL_FROM` to
`onboarding@resend.dev` with a Resend API key. Resend then only sends to the
address of your Resend account.

## Closing sign-up

A service that only its developer uses, such as telemetry, does not need anyone
else to sign up. Sign up yourself, confirm your email, then set `SIGN_UP` to
`closed`. The login page then says so and new sign-ups get `403`, while
existing accounts keep working. Any value other than `open` also closes sign-up,
so a typo keeps it closed.

## Building the login pages

The service only has an API, so the app shows the pages. After signing up,
ask for the six-digit code from the email, and send it to `/v1/email/confirm`
with the email. Then:

1. Send the email and password to `/v1/login`.
2. If a `two_factor_token` comes back, ask for the second step from
   `two_factor_methods`.
3. For a code, send it to `/v1/login/totp` or `/v1/login/recovery_code`.
4. For a passkey, pass the options from `/v1/login/passkey/start` to
   `navigator.credentials.get()`, then send the result to
   `/v1/login/passkey/finish`.

Setting up works the same way. Show the `uri` from `/v1/totp/setup` as a QR
code, and pass the options from `/v1/passkeys/register/start` to
`navigator.credentials.create()`. Passkeys only work on the website that
`PASSKEY_ORIGIN` names.

Show recovery codes as soon as they come back, because they cannot be shown
again.

## Logging in from an app

1. Make a random `code_verifier` and `state`, and the `code_challenge` from the
   verifier.
2. Open `/v1/app_login?code_challenge=...&state=...` on the service in the
   browser.
3. When the browser opens the app's address with a `code` and a `state`, check
   that the `state` is the same.
4. Send the `code` and the `code_verifier` to `/v1/app_login/finish`, and keep
   the session token in the system's keychain.

The website shows `AppLogin` from the [auth
pages](../web/README.md#logging-in-to-an-app) at `/connect`.

## Writing requests

A request for logged-in accounts asks for `LoggedInAccountId`:

```python
@router.get("/v1/notes")
def list_notes(
    account_id: LoggedInAccountId,
    connection: DatabaseConnection,
) -> NoteList:
    return NoteList(notes=notes.list_notes(connection, account_id))
```

A service key works the same way as a session token. Create it with
`create_token`, show it once, and save only `hash_token` of it:

```python
service_key = create_token()

connection.execute(
    "INSERT INTO service_keys (id, account_id, key_hash) VALUES (%s, %s, %s)",
    [
        key_id,
        account_id,
        hash_token(service_key),
    ],
)
```

## Admins

No request can make someone an admin. The developer marks an account as an admin
directly in the database, such as in Neon's SQL editor:

```sql
UPDATE accounts SET is_admin = true WHERE email = 'you@example.com';
```

A request only for admins asks for `AdminAccountId`, which returns `403` to
anyone else:

```python
@router.put("/v1/admin/settings")
def save_settings(
    account_id: AdminAccountId,
    connection: DatabaseConnection,
) -> None:
    ...
```

## Asking for agreement

To ask people to agree to something, such as the terms of service, choose a
`type` for it and a `version` for its text:

1. After the login, get `/v1/agreements`. If it has the current version, go on.
2. Otherwise show the text. When the person agrees, post the `type`, the
   `version` and the name of your `app`.
3. When the text changes, change the version. The app then asks everybody again.

The [web pages](../web/README.md#asking-for-agreement) do all of this. An app on
a computer or phone sends the requests itself.

Keep the text of every version, such as in git, to show later what was signed.

## Storing more about each account

Keep the service's own details about an account, such as a display name, in a
table that points at `accounts.id`:

```sql
CREATE TABLE profiles (
    account_id uuid PRIMARY KEY REFERENCES accounts ON DELETE CASCADE,
    display_name text NOT NULL
);
```

Its requests read the account from `LoggedInAccountId`, as in
[writing requests](#writing-requests). Deleting an account deletes its profile
too.

## Sending emails another way

Emails go out by SMTP by default. To use an email provider's API instead, give
the library a function that takes the address, subject and text, and raises
`EmailNotSentError` if sending fails. For example, with Resend:

```python
import httpx, os
from mre_auth.emails import EmailNotSentError, set_email_sender


def send_with_resend(to_address: str, subject: str, text: str) -> None:
    email = {
        "from": os.environ["EMAIL_FROM"],
        "to": [to_address],
        "subject": subject,
        "text": text,
    }
    headers = {"Authorization": f"Bearer {os.environ['RESEND_API_KEY']}"}
    url = "https://api.resend.com/emails"
    response = httpx.post(url, json=email, headers=headers)

    if response.is_error:
        raise EmailNotSentError(response.text)


set_email_sender(send_with_resend)
```

Call it once, where the app starts. The SMTP settings are then not needed.

To change what the emails say, give `set_email_writer` a function that takes the
purpose and the code, and returns an `Email`. The purpose is
`email_verification`, `email_change` or `password_reset`, and the email has to
contain the code:

```python
from mre_auth.emails import Email, EmailPurpose, set_email_writer


def write_email(purpose: EmailPurpose, code: str) -> Email:
    if purpose == "password_reset":
        subject = "Reset your password"
    else:
        subject = "Confirm your email"

    return Email(subject=subject, text=f"Your code is {code}.")


set_email_writer(write_email)
```

## Counting accounts

To count sign-ups and deleted accounts, give the library a function that takes
the event, which is `account.created` or `account.deleted`:

```python
from mre_auth.accounts import AccountEvent, set_account_listener


def count_account(event: AccountEvent) -> None:
    record_metric(event)


set_account_listener(count_account)
```

An account counts as created once its email is confirmed. The function runs
after the response is sent, so nobody waits for it.

## Changing it

Run the tests from the `auth` folder, with any Postgres database:

```bash
uv sync --group development
TEST_DATABASE_URL="postgresql://localhost/postgres" uv run pytest
```

They create a schema named `auth_test`, and delete it afterwards. Then [give the
apps the change](../../README.md#changing-a-library).
