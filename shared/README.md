# Shared library

The web code that every service needs: accounts, sessions and the database
connection. Services import it as `shared_library`.

```text
shared/
├── lib/
│   ├── account_routes.py   # signup, login and logout requests
│   ├── accounts.py         # the work behind them
│   ├── authentication.py   # checks session tokens
│   ├── database.py         # connects to Postgres
│   ├── bad_input.py        # error responses without private input
│   ├── schemas.py          # account requests and text types
│   └── tokens.py           # creates and hashes tokens
├── database/accounts.sql
├── docs/
└── tests/
```

- [Usage](docs/usage.md): adding it to a service and changing it
- [Architecture](docs/architecture.md): how it works
- [Contracts](docs/contracts.md): every request, module and function
