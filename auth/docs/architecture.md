# Architecture

This library handles everything about accounts for every service: signing up,
logging in, two-factor authentication, password resets and email changes. It
also holds the database connection, because all of this needs it.

Only the code is shared. Each service has its own database, so an account in one
service is separate from an account in another.

## Main parts

| Module           | What it does                                       |
| ---------------- | -------------------------------------------------- |
| `routes`         | Receives every account request                     |
| `accounts`       | Creates accounts, checks passwords, keeps sessions |
| `two_factor`     | Runs second steps and recovery codes               |
| `passkeys`       | Registers passkeys and checks their signatures     |
| `emails`         | Sends reset and confirmation codes                 |
| `app_logins`     | Logs an app in through the browser                 |
| `authentication` | Reads the session token of a request               |
| `database`       | Opens one database connection for each request     |
| `errors`         | Reports bad input without repeating it             |
| `settings`       | Reads settings and names any that are missing      |
| `tokens`         | Creates random tokens and their hashes             |

The files in `database/` create the tables, in the order of their numbers.

See [usage](usage.md) for adding it to a service, and
[contracts](contracts.md) for every request.

## Confirming emails

Signing up emails a code, and the account can log in once the code comes back to
`/v1/email/confirm`. Until then, signing up again with the same email replaces
the password, so whoever owns the inbox ends up with the account. Someone who
signs up with another person's email never gets in, because they never see the
code.

A password reset also confirms the email, because its code arrives in the same
inbox.

## Logging in

```text
 Email and password
        |
        v
 POST /v1/login --- two-factor off ---> session token
        |
        | two-factor on
        v
 Two-factor token, valid for 5 minutes
        |
        v
 POST /v1/login/totp           code from the authenticator app
 POST /v1/login/passkey/...    signature from a passkey
 POST /v1/login/recovery_code  a recovery code
        |
        v
 Session token
```

The password always comes first. The second step is a separate request, and it
only works with the two-factor token from a right password.

The session token comes back in the response, and also in a `__Host-session`
cookie for browsers. The cookie is `HttpOnly`, so page scripts cannot read it,
and `SameSite=Strict`, so other websites cannot make the browser send it. The
`__Host-` prefix makes browsers refuse a cookie of that name set by any other
host, such as a sibling subdomain. Apps and
scripts send the token as `Authorization: Bearer <token>` instead.

| Rule                                   | Why                               |
| -------------------------------------- | --------------------------------- |
| Sessions last 30 days                  | A stolen token stops working      |
| A login ends after 5 wrong steps       | Six digits cannot be guessed      |
| 10 wrong second steps an hour          | New logins give no more guesses   |
| An email code ends after 5 wrong tries | Six digits cannot be guessed      |
| 5 email codes a day for each purpose   | Inboxes and the quota stay safe   |
| Each authenticator code works once     | A seen code cannot be reused      |
| Each recovery code works once          | A used code cannot be reused      |
| Unknown emails are as slow             | The time does not reveal accounts |
| Passwords, tokens and codes are hashed | A stolen database hides them      |

These sessions only say which account is logged in. They are separate from the
sessions of the [encryption library](../../encryption/docs/architecture.md),
which also unlock a member's private key.

## Logging in to an app

An app on a computer or phone sends people to the website to log in, so it never
sees their password and every second step works.

```text
 App        makes a secret verifier and its hash, the challenge
  |
  v
 GET /v1/app_login          sends the browser to the website's /connect page
  |
  v
 Website    the person logs in and allows the app
  |
  v
 POST /v1/app_login/start   returns a code, which the page hands to the app
  |
  v
 POST /v1/app_login/finish  the app sends the code and the verifier
  |
  v
 Session token              the app's own, separate from the browser's
```

The code works once, within 2 minutes, and only with the verifier, which never
leaves the app. The page decides which address opens the app, so a link cannot
send the code anywhere else.

## Two-factor authentication

An account turns it on by adding a second step:

| Second step       | How it works                                      |
| ----------------- | ------------------------------------------------- |
| Authenticator app | An app such as Google Authenticator shows codes   |
| Passkey           | A phone, laptop or security key signs a challenge |

Turning on the first one returns 10 recovery codes, for when the phone is lost.
Turning on another one returns new codes only if none are left.
Turning off the last one turns two-factor authentication off and deletes the
codes.

A passkey only works on the website it was made for, which the
`PASSKEY_ORIGIN` setting names. A website that looks the same but has another
address cannot use it.

## Admins

An account is an admin when its `is_admin` column is true. No request can set
it, so only the developer can, directly in the database. Signing up again with
an unconfirmed email clears it, along with replacing the password.

## Changing how an account signs in

Every change to a password, email or second step asks for the current password.
Someone with a stolen session token can then use the account, but cannot lock
its owner out.

| Change          | What happens                            |
| --------------- | --------------------------------------- |
| Change password | The other sessions end                  |
| Reset password  | Every session ends, two-factor stays on |
| Change email    | The new address changes once confirmed  |

Reset and confirmation codes are six digits, go out by email, and come back with
the email they were sent to. Each works once, within 15 minutes, and stops
working after 5 wrong tries. Asking again replaces it. An account gets a code at
most once a minute and 5 times a day for each purpose.

Guesses and requests for a code lock the account's row, so ones sent at once are
counted one at a time.

Emails go out by SMTP, with a default text. A service can replace either, such
as with an email provider's API, through `set_email_sender` and
`set_email_writer`.

## Database connections

Each request gets its own connection, which commits after the request succeeds
and before the response is sent. A client is told of success only once its data
is saved, and a failed request saves nothing. The one exception is a wrong
second step, which is counted even though the request fails.

Prepared statements are off, so pooled database URLs, such as Neon's, work.

## If something leaks

| What leaks    | What is affected                                     |
| ------------- | ---------------------------------------------------- |
| Password      | The account, unless two-factor authentication is on  |
| Session token | The account until the password changes, not sign-in  |
| Database      | Emails, authenticator secrets and unused email codes |
| Email inbox   | The account, unless two-factor authentication is on  |

Authenticator secrets are saved as they are, because the service has to read
them to check codes. A stolen database alone is still not enough to log in,
since the password is needed first.
