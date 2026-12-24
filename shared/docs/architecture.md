# Architecture

This library holds the web code that every service needs: signing up, logging
in, sessions and the database connection. Each service installs it, so a fix
here reaches all of them.

Only the code is shared. Each service has its own database, so an account in one
service is separate from an account in another.

## Main parts

| Module           | What it does                                    |
| ---------------- | ----------------------------------------------- |
| `account_routes` | Receives the signup, login and logout requests  |
| `accounts`       | Creates accounts, checks passwords and sessions |
| `authentication` | Reads the session token of a request            |
| `database`       | Opens one database connection for each request  |
| `bad_input`      | Reports bad input without repeating it          |
| `schemas`        | Defines the account requests and text types     |
| `tokens`         | Creates random tokens and their hashes          |

`database/accounts.sql` creates the `accounts` and `sessions` tables.

See [usage](usage.md) for adding it to a service, and
[contracts](contracts.md) for every request and function.

## What it does and what services do

| The library                    | Each service                         |
| ------------------------------ | ------------------------------------ |
| Signs up, logs in and logs out | Its own requests and tables          |
| Checks session tokens          | Checks its own service keys          |
| Creates and hashes tokens      | Decides what a service key opens     |
| Opens the database connection  | Sets `DATABASE_URL` for its database |

Add something here only when every service needs exactly the same thing.

## Logging in

```text
 Developer
    |
    | email and password
    v
 POST /v1/login     checks the password against its Argon2id hash
    |
    | saves the SHA-256 hash of a new session token
    v
 Database
    |
    v
 The session token goes back to the developer
```

The developer then sends the token as `Authorization: Bearer <token>`. A request
that needs a logged-in account asks for `LoggedInAccountId`, which hashes the
token and looks it up.

| Rule                            | Why                                    |
| ------------------------------- | -------------------------------------- |
| Sessions last 30 days           | A stolen token stops working           |
| Logging out ends one session    | Other devices stay logged in           |
| Emails are saved in lowercase   | One address cannot sign up twice       |
| Unknown emails are as slow      | The time does not reveal accounts      |
| Passwords and tokens are hashed | A stolen database does not reveal them |

These sessions only say which account is logged in. They are separate from the
sessions of the [encryption library](../../encryption/docs/architecture.md),
which also unlock a member's private key.

## Database connections

Each request gets its own connection, which commits after the request succeeds
and before the response is sent. A client is told of success only once its data
is saved, and a failed request saves nothing.

Prepared statements are off, so the pooled database URL on Vercel works.

## Bad input

FastAPI repeats the input in its error responses, and input can hold a password
or private details. `report_bad_input` returns only where the input is wrong and
why.

## Changing it

A change reaches every service the next time it is installed and deployed. Run
the tests of this library and of each service before deploying.
