# Contracts

## Requests

`routes.router` adds these requests to a service. Bodies are JSON, and the
session token is sent as `Authorization: Bearer <token>`. A successful request
returns `200`, or `201` if it created something, or `204` if it returns nothing.

### Logging in

These need no session. Every request after `/v1/login` also sends the
`two_factor_token` from its result. A login result has a `session_token`, or a
`two_factor_token` with the `two_factor_methods` that can finish the login,
from `totp` and `passkey`.

| Request                         | Sends               | Returns         |
| ------------------------------- | ------------------- | --------------- |
| `POST /v1/signup`               | `email`, `password` | Nothing         |
| `POST /v1/login`                | `email`, `password` | A login result  |
| `POST /v1/login/totp`           | `code`              | `session_token` |
| `POST /v1/login/recovery_code`  | `code`              | `session_token` |
| `POST /v1/login/passkey/start`  | Nothing else        | Passkey options |
| `POST /v1/login/passkey/finish` | `credential`        | `session_token` |

### Account

These need the session token. The account has the `email`, `is_admin`, whether
`totp` is on, its `passkeys` with their `id` and `name`, and how many
`recovery_codes_left`.

| Request                    | Sends                      | Returns     |
| -------------------------- | -------------------------- | ----------- |
| `POST /v1/logout`          | Nothing                    | Nothing     |
| `GET /v1/account`          | Nothing                    | The account |
| `POST /v1/password/change` | `password`, `new_password` | Nothing     |
| `POST /v1/email/change`    | `password`, `new_email`    | Nothing     |

### Codes sent by email

These need no session, because the code proves who is asking. Signing up sends
a code that `/v1/email/confirm` takes, and so does `/v1/email/change`. An
account logs in once its email is confirmed. For a new email, send the new
address, the one the code went to.

| Request                    | Sends                           | Returns |
| -------------------------- | ------------------------------- | ------- |
| `POST /v1/password/forgot` | `email`                         | Nothing |
| `POST /v1/password/reset`  | `email`, `code`, `new_password` | Nothing |
| `POST /v1/email/confirm`   | `email`, `code`                 | Nothing |

### Second steps

These need the session token. Recovery codes come back as `recovery_codes`, and
a new passkey also returns its `id` and `name`.

| Request                             | Sends                | Returns         |
| ----------------------------------- | -------------------- | --------------- |
| `POST /v1/totp/setup`               | `password`           | `uri`           |
| `POST /v1/totp/enable`              | `code`               | Recovery codes  |
| `POST /v1/totp/disable`             | `password`           | Nothing         |
| `POST /v1/passkeys/register/start`  | `password`           | Passkey options |
| `POST /v1/passkeys/register/finish` | `name`, `credential` | The passkey     |
| `DELETE /v1/passkeys/<id>`          | `password`           | Nothing         |
| `POST /v1/recovery_codes`           | `password`           | Recovery codes  |

## Fields

| Field            | Rule                                                 |
| ---------------- | ---------------------------------------------------- |
| `email`          | Up to 254 characters, one account per address        |
| `password`       | At least 12 characters for a new one                 |
| `code`           | Six digits, or a recovery code to log in             |
| `uri`            | The link that authenticator apps read from a QR code |
| `credential`     | What `navigator.credentials` returned, as JSON       |
| Passkey options  | What to pass to `navigator.credentials`, as JSON     |
| `recovery_codes` | 10 codes, shown once, or none if some are left       |

Emails are compared in any case, and recovery codes with or without dashes.

## Errors

| Status | When it is returned                                  |
| ------ | ---------------------------------------------------- |
| `401`  | A wrong email, password, code or second step         |
| `403`  | Wrong password, unconfirmed email, or not an admin   |
| `404`  | You have no passkey with this ID                     |
| `409`  | The email is taken, or the change is already made    |
| `422`  | The input breaks a rule, or a passkey does not match |
| `502`  | The email could not be sent                          |
| `503`  | A setting this request needs is missing              |

Each of these has a `detail` that says what is wrong. A `401` also comes back
when a session or a login has ended.

## Modules

Services import these from `mre_auth`.

| Name                  | Module           | What it is                     |
| --------------------- | ---------------- | ------------------------------ |
| `router`              | `routes`         | Every request above            |
| `LoggedInAccountId`   | `authentication` | The account's ID, or a `401`   |
| `AdminAccountId`      | `authentication` | An admin's ID, or a `403`      |
| `BearerToken`         | `authentication` | The token, or a `401`          |
| `DatabaseConnection`  | `database`       | Commits if the request works   |
| `connect_to_database` | `database`       | A connection outside a request |
| `report_bad_input`    | `errors`         | The response for bad input     |
| `create_token`        | `tokens`         | A new random token             |
| `hash_token`          | `tokens`         | The hash to save               |
| `Text`, `Name`        | `schemas`        | Text Postgres can store        |
| `set_email_sender`    | `emails`         | Replaces how emails are sent   |
| `set_email_writer`    | `emails`         | Replaces what emails say       |
| `Email`               | `emails`         | A subject and text             |
| `EmailNotSentError`   | `emails`         | Raised when sending fails      |
