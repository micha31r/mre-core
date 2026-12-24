# Contracts

## Requests

`account_routes.router` adds these requests to a service.

| Request           | Sends               | Returns         |
| ----------------- | ------------------- | --------------- |
| `POST /v1/signup` | `email`, `password` | Nothing         |
| `POST /v1/login`  | `email`, `password` | `session_token` |
| `POST /v1/logout` | The session token   | Nothing         |

Bodies are JSON, and the session token is sent as
`Authorization: Bearer <token>`. A successful request returns `200`, or `204`
if it returns nothing.

| Field      | Rule                                                      |
| ---------- | --------------------------------------------------------- |
| `email`    | Up to 254 characters, one account per address in any case |
| `password` | At least 12 characters                                    |

| Status | When it is returned                                |
| ------ | -------------------------------------------------- |
| `401`  | The email or password is wrong, or a session ended |
| `409`  | The email already has an account                   |
| `422`  | The input breaks a rule above                      |

## Modules

Import these from `shared_library`.

### account_routes

| Name     | What it is                            |
| -------- | ------------------------------------- |
| `router` | The signup, login and logout requests |

### authentication

| Name                | What it is                                     |
| ------------------- | ---------------------------------------------- |
| `LoggedInAccountId` | The ID of the logged-in account, or a `401`    |
| `BearerToken`       | The token of a request, or a `401` without one |

### database

| Name                  | What it is                                     |
| --------------------- | ---------------------------------------------- |
| `DatabaseConnection`  | A connection that commits if the request works |
| `connect_to_database` | Opens a connection outside of a request        |

### accounts

| Function          | What it does                                  |
| ----------------- | --------------------------------------------- |
| `sign_up`         | Creates an account, or returns False if taken |
| `log_in`          | Returns a new session token, or None          |
| `log_out`         | Ends one session                              |
| `find_account_id` | Returns the account of a session, or None     |

### tokens

| Function       | What it does                                   |
| -------------- | ---------------------------------------------- |
| `create_token` | Returns a new random token                     |
| `hash_token`   | Returns the SHA-256 hash to save in a database |

### bad_input

| Name               | What it is                       |
| ------------------ | -------------------------------- |
| `report_bad_input` | The error response for bad input |

### schemas

| Name             | What it is                    |
| ---------------- | ----------------------------- |
| `Text`           | Text that Postgres can store  |
| `Name`           | Text that is not empty        |
| `SignUpRequest`  | What `POST /v1/signup` sends  |
| `LogInRequest`   | What `POST /v1/login` sends   |
| `CreatedSession` | What `POST /v1/login` returns |

## Tables

| Table      | What it holds                                      |
| ---------- | -------------------------------------------------- |
| `accounts` | The ID, email and password hash of each account    |
| `sessions` | The token hash, account and expiry of each session |

Deleting an account also deletes its sessions.
