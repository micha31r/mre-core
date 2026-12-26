# mre-core

The libraries that [mre-yap](https://github.com/micha31r/mre-yap),
[mre-telemetry](https://github.com/micha31r/mre-telemetry) and
[mre-shortener](https://github.com/micha31r/mre-shortener) are built on. An app
installs only the ones it needs, straight from this repo.

- [`encryption/`](encryption/docs/usage.md): encrypts data and shares keys, in
  Python
- [`auth/`](auth/README.md): accounts and two-factor authentication, in Python
- [`auth/web/`](auth/web/README.md): login, account and agreement pages for it,
  in React
- [`ui/`](ui/README.md): the look, page frame and pages for visitors of the
  apps, in React

## Changing a library

Install [uv](https://docs.astral.sh/uv/) and Node, then run this from the repo
folder:

```bash
(cd encryption && uv sync --all-groups)
(cd auth && uv sync --all-groups)
npm install
```

`npm run check` checks the types of the React code. The Python tests are
described in each library's docs.

Apps use the version that a tag names, so a change reaches an app only when it
moves to a newer one:

1. Push the change and a new tag, such as `v0.3.0`.
2. Put the tag into the app's `pyproject.toml` and `package.json`, then run `uv
   lock` and `npm install`.
3. If the change adds a file to `auth/database/`, run it once in the app's
   database before you deploy the app:

```bash
psql "$DATABASE_URL" -f auth/database/005_nicknames.sql
```
