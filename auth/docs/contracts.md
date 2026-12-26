# Contracts

## Requests

`routes.router` adds these requests to a service. Bodies are JSON. A successful
request returns `200`, or `201` if it created something, or `204` if it returns
nothing.

Finishing a login returns the session token, and also sets it in a
`__Host-session` cookie for browsers. Later requests send it as
`Authorization: Bearer <token>`, or a browser sends the cookie on its own.
Logging out ends the session and clears the cookie, and works even after the
session has ended.

### Logging in

These need no session. Every request after `/v1/login` also sends the
`two_factor_token` from its result. A login result has a `session_token`, or a
`two_factor_token` with the `two_factor_methods` that can finish the login,
from `totp` and `passkey`.

| Request                         | Sends               | Returns         |
| ------------------------------- | ------------------- | --------------- |
| `GET /v1/signup`                | Nothing             | If it is `open` |
| `POST /v1/signup`               | `email`, `password` | Nothing         |
| `POST /v1/login`                | `email`, `password` | A login result  |
| `POST /v1/login/totp`           | `code`              | `session_token` |
| `POST /v1/login/recovery_code`  | `code`              | `session_token` |
| `POST /v1/login/passkey/start`  | Nothing else        | Passkey options |
| `POST /v1/login/passkey/finish` | `credential`        | `session_token` |

### Logging in to an app

| Request                     | Sends                     | Returns         |
| --------------------------- | ------------------------- | --------------- |
| `GET /v1/app_login`         | `code_challenge`, `state` | A redirect      |
| `POST /v1/app_login/start`  | `code_challenge`          | `code`          |
| `POST /v1/app_login/finish` | `code`, `code_verifier`   | `session_token` |
| `GET /v1/app_account`       | Nothing                   | A redirect      |

The browser opens the first one, with its fields in the URL. It leads to
`/connect` on the website, with the same fields. The page needs a session for
the second one, then opens the app with the `code` and the `state`. The app
sends the last one without a session.

### Account

These need the session token. The account has its `id`, the `email`, `is_admin`,
whether `totp` is on, its `passkeys` with their `id` and `name`, and how many
`recovery_codes_left`.

| Request                    | Sends                      | Returns     |
| -------------------------- | -------------------------- | ----------- |
| `GET /v1/account`          | Nothing                    | The account |
| `DELETE /v1/account`       | `password`                 | Nothing     |
| `POST /v1/logout`          | Nothing                    | Nothing     |
| `POST /v1/password/change` | `password`, `new_password` | Nothing     |
| `POST /v1/email/change`    | `password`, `new_email`    | Nothing     |

### Agreements

These need the session token. They record what an account has agreed to, such as
the terms of service.

| Request                        | Sends                    | Returns         |
| ------------------------------ | ------------------------ | --------------- |
| `GET /v1/agreements`           | Nothing                  | What was signed |
| `POST /v1/agreements`          | `type`, `version`, `app` | Nothing         |
| `DELETE /v1/agreements/<type>` | Nothing                  | Nothing         |

The first returns the `type`, `version`, `app` and `signed_at` of each agreement
that the account has signed and not withdrawn. The last one withdraws every
version of a type. The database keeps withdrawn ones too, with both times.

### Codes sent by email

These need no session, because the code proves who is asking. Signing up sends
a code that `/v1/email/confirm` takes, and so does `/v1/email/change`.
`/v1/email/resend` sends a new one to an unconfirmed account. An account logs
in once its email is confirmed. For a new email, send the new address, the one
the code went to.

| Request                    | Sends                           | Returns |
| -------------------------- | ------------------------------- | ------- |
| `POST /v1/password/forgot` | `email`                         | Nothing |
| `POST /v1/password/reset`  | `email`, `code`, `new_password` | Nothing |
| `POST /v1/email/resend`    | `email`                         | Nothing |
| `POST /v1/email/confirm`   | `email`, `code`                 | Nothing |

An account gets a code at most once a minute and 5 times a day for each
purpose. `/v1/password/forgot` and `/v1/email/resend` return `204` either way,
so they do not show which emails have an account.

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
| `code`           | Six digits, or a reset or recovery code              |
| `code_verifier`  | A long random text that the app keeps to itself      |
| `code_challenge` | Its SHA-256 hash, in base64url without padding       |
| `state`          | A random text that the app checks when it comes back |
| `uri`            | The link that authenticator apps read from a QR code |
| `credential`     | What `navigator.credentials` returned, as JSON       |
| Passkey options  | What to pass to `navigator.credentials`, as JSON     |
| `recovery_codes` | 10 codes, shown once, or none if some are left       |
| `type`           | A name for the agreement, such as `terms`            |
| `version`        | The version of its text, such as `2026-12-27`        |
| `app`            | The app that showed it, such as `iPhone 1.0`         |

Emails are compared in any case, and reset and recovery codes also with or
without dashes.

## Errors

| Status | When it is returned                                                |
| ------ | ------------------------------------------------------------------ |
| `401`  | A wrong email, password, code or second step                       |
| `403`  | Wrong password, unconfirmed email, not an admin, sign-up closed    |
| `404`  | You have no passkey with this ID                                   |
| `409`  | The email is taken, or the change is already made                  |
| `422`  | The input breaks a rule, or a passkey does not match               |
| `429`  | Too many wrong passwords or steps, codes or sign-ups               |
| `502`  | The email could not be sent                                        |
| `503`  | A setting this request needs is missing                            |

Each of these has a `detail` that says what is wrong. A `401` also comes back
when a session or a login has ended, and a `403` when another website sent the
request.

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
