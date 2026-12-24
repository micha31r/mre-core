# mre-core

Shared building blocks for my projects.

| Folder           | What it is                                          |
| ---------------- | --------------------------------------------------- |
| `encryption/`    | A Python library that encrypts data and shares keys |
| `shared/`        | Accounts and database code that every service uses  |
| `telemetry/`     | A service that collects events from apps            |
| `transcription/` | A service that turns recordings into clean text     |

Each folder has its own README and docs.

## Installing the dependencies

Install [uv](https://docs.astral.sh/uv/), then run this from the repo folder:

```bash
for folder in encryption shared telemetry transcription; do
  (cd "$folder" && uv sync --all-groups)
done
```

Each folder gets its own `.venv` with everything it needs, including the tools
for running its tests.

## Getting types in the editor

Point the editor's Python interpreter at the `.venv` of the folder you are
working in, such as `telemetry/.venv`. In VS Code, run "Python: Select
Interpreter".

After changing `encryption` or `shared`, run `uv sync --all-groups` in each
service, so that its copy of the library and its types match.
