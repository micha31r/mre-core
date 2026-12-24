# Usage

## Adding it to a service

Install the library from this repo, the same way as the encryption library:

```bash
pip install \
  "git+https://github.com/micha31r/mre-core.git#subdirectory=auth"
```

With uv, add it to the app's `pyproject.toml` instead:

```toml
[project]
dependencies = ["auth-library"]

[tool.uv.sources.auth-library]
git = "https://github.com/micha31r/mre-core.git"
subdirectory = "auth"
```

The repo is private, so wherever the app is built needs access to it, such as a
GitHub token. The services in this repo use `path = "../auth"` instead, so on
Vercel, keep the setting that includes files outside the root directory on.

Add the account requests and the error response to its app:

```python
from auth_library.errors import report_bad_input
from auth_library.routes import router as auth_router
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError


app = FastAPI(title="Notes")

app.exception_handler(RequestValidationError)(report_bad_input)

app.include_router(auth_router)
```

Create its tables before the app's own, and set `DATABASE_URL`. The library
comes with its tables in `schema.sql`:

```bash
python -c "
from importlib.resources import files
print(files('auth_library').joinpath('schema.sql').read_text())
" | psql "$DATABASE_URL"
```

## Settings

Set only the settings of the features the service uses. A request that needs a
missing one returns a `503` that names it.

| Environment variable | What it is for                                      |
| -------------------- | --------------------------------------------------- |
| `DATABASE_URL`       | The Postgres database, always needed                |
| `APP_NAME`           | The name in emails, authenticator apps and passkeys |
| `EMAIL_FROM`         | The sender, such as `Notes <hi@example.com>`        |
| `SMTP_HOST`          | The email provider's SMTP server                    |
| `SMTP_PORT`          | Its port, usually `587`                             |
| `SMTP_USERNAME`      | The login for the SMTP server                       |
| `SMTP_PASSWORD`      | The password or API key for the SMTP server         |
| `PASSKEY_RP_ID`      | The website's domain, such as `example.com`         |
| `PASSKEY_ORIGIN`     | The address, such as `https://example.com`          |

Signing up, password resets and email changes need the email settings and
`APP_NAME`. Passkeys need the passkey settings, and the authenticator app needs
`APP_NAME`. Any provider with
SMTP works, such as Resend, Postmark or Amazon SES.

## Building the login screens

The service only has an API, so the app shows the screens. After signing up,
ask for the code from the email and send it to `/v1/email/confirm`. Then:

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

## Changing it

A change reaches every service, so run the tests of this library and of each
service. Run these from the `auth` folder, with any Postgres database:

```bash
uv sync --group development
TEST_DATABASE_URL="postgresql://localhost/postgres" uv run pytest
```

Then run `uv sync --group development` in each service to pick up the change,
and deploy each service again.

The tests create a schema named `auth_test`, and delete it afterwards.
