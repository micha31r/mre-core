# Auth library

Sign up, log in, two-factor authentication, agreements and the database
connection for a FastAPI service, which installs it from this repo and imports
it as `mre_auth`.

```text
auth/
├── lib/
│   ├── routes.py           # every account request
│   ├── accounts.py         # accounts, passwords and sessions
│   ├── two_factor.py       # second steps and recovery codes
│   ├── passkeys.py         # passkeys
│   ├── emails.py           # password reset and email change
│   ├── app_logins.py       # logging in to an app from the browser
│   ├── agreements.py       # what an account has agreed to
│   ├── authentication.py   # checks session tokens
│   ├── database.py         # connects to Postgres
│   ├── print_tables.py     # prints the SQL that creates the tables
│   ├── errors.py           # error responses without private input
│   ├── schemas.py          # what requests send and return
│   ├── settings.py         # reads environment variables
│   └── tokens.py           # creates and hashes tokens
├── database/               # creates the tables, in order
├── docs/
├── tests/
└── web/                    # login and account screens for React apps
```

- [Usage](docs/usage.md): adding it to a service, settings and changing it
- [Architecture](docs/architecture.md): how it works
- [Contracts](docs/contracts.md): every request, field and error
