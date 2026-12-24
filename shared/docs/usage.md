# Usage

## Adding it to a service

Add the library to the service's `pyproject.toml`:

```toml
[project]
dependencies = ["shared-library"]

[tool.uv.sources]
shared-library = {path = "../shared"}
```

Add the account requests and the error response to its app:

```python
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from shared_library import account_routes
from shared_library.bad_input import report_bad_input


app = FastAPI(title="Notes")

app.exception_handler(RequestValidationError)(report_bad_input)

app.include_router(account_routes.router)
```

Create the tables before the service's own, and set `DATABASE_URL`:

```bash
psql "$DATABASE_URL" -f ../shared/database/accounts.sql
psql "$DATABASE_URL" -f database/schema.sql
```

On Vercel, keep the setting that includes files outside the root directory on,
because the build installs the library from `shared`.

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
service. Run these from the `shared` folder, with any Postgres database:

```bash
uv sync --group development
TEST_DATABASE_URL="postgresql://localhost/postgres" uv run pytest
```

Then run `uv sync --group development` in each service to pick up the change,
and deploy each service again.

The tests create a schema named `shared_test`, and delete it afterwards.
