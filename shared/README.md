# Shared library

The web code that every service needs: accounts, sessions and the database
connection. Import it from `shared_library`.

Only the code is shared. Each service has its own database, so its accounts are
separate from those of other services.

## What is in it

| Module           | What it holds                                   |
| ---------------- | ----------------------------------------------- |
| `account_routes` | `POST /v1/signup`, `/v1/login` and `/v1/logout` |
| `accounts`       | The work behind those requests                  |
| `authentication` | `LoggedInAccountId` and `BearerToken`           |
| `database`       | `DatabaseConnection`, one for each request      |
| `bad_input`      | An error response without the private input     |
| `schemas`        | `Text` and `Name`, and the account requests     |
| `tokens`         | Creates and hashes tokens, such as service keys |

`database/accounts.sql` creates the `accounts` and `sessions` tables.

Add something here only when every service needs exactly the same thing.

## Using it in a service

Add the library to the service's `pyproject.toml`:

```toml
[project]
dependencies = ["shared-library"]

[tool.uv.sources]
shared-library = {path = "../shared"}
```

Add the account requests and the error response to its app:

```python
app = FastAPI(title="Notes")

app.exception_handler(RequestValidationError)(report_bad_input)

app.include_router(account_routes.router)
```

Run `database/accounts.sql` before the service's own schema, and set
`DATABASE_URL`. A request for logged-in accounts then looks like this:

```python
@router.get("/v1/notes")
def list_notes(
    account_id: LoggedInAccountId,
    connection: DatabaseConnection,
) -> NoteList:
    return NoteList(notes=notes.list_notes(connection, account_id))
```

## Changing it

A change reaches every service, so run the tests of this library and of each
service. Run these from the `shared` folder, with any Postgres database:

```bash
uv sync --group development
TEST_DATABASE_URL="postgresql://localhost/postgres" uv run pytest
```

Then run `uv sync --group development` in each service to pick up the change,
and deploy each service again.
