# mre-core

| Folder           | What it is                                          |
| ---------------- | --------------------------------------------------- |
| `encryption/`    | A Python library that encrypts data and shares keys |
| `auth/`          | Accounts and two-factor authentication for services |
| `telemetry/`     | A service that collects events from apps            |
| `transcription/` | A service that turns recordings into clean text     |

Each folder has its own README and docs. The `web/` folders inside `auth`,
`telemetry` and `transcription` hold React apps and their shared login screens.

## Installing the dependencies

Install [uv](https://docs.astral.sh/uv/), then run this from the repo folder:

```bash
for folder in encryption auth telemetry transcription; do
  (cd "$folder" && uv sync --all-groups)
done
```

Each folder gets its own `.venv` with everything it needs, including the tools
for running its tests.

## Changing the tables

The files in a `database/` folder run in the order of their numbers, and each
one runs once in every database. To change the tables:

1. Add a file with the next number, such as `003_nicknames.sql`.
2. Run it in the database of each deployed service that uses the tables. The
   ones in `auth` are used by every service.
3. Deploy the services.

```bash
psql "$DATABASE_URL" -f auth/database/003_nicknames.sql
```

## Getting types in the editor

Point the editor's Python interpreter at the `.venv` of the folder you are
working in, such as `telemetry/.venv`. In VS Code, run "Python: Select
Interpreter".

After changing `encryption` or `auth`, run `uv sync --all-groups` in each
service, so that its copy of the library and its types match.
