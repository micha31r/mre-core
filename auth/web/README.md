# Auth pages

React pages for the auth library in `auth/lib`: logging in, signing up, the
second step, password resets, agreements and account settings. They have the
look and the page frame of [`ui/`](../../ui/README.md).

## Adding it to an app

Add [`ui/`](../../ui/README.md#adding-it-to-an-app) first. It is in the same
package, so the pages only need two more packages:

```bash
npm install @simplewebauthn/browser qrcode.react
```

## What it exports

| Name               | What it is                                              |
| ------------------ | ------------------------------------------------------- |
| `AuthProvider`     | Shares the account, and shows the pages of the login    |
| `useAuth`          | The account, the app's name and `logOut`                |
| `RequireAuth`      | Its children when logged in, else goes to the login     |
| `RequireAgreement` | Its children once the person agreed, else asks them     |
| `AgreementRow`     | Withdraws an agreement, in the app's settings           |
| `AppShell`         | The `AppFrame` of `ui`, with the account's settings     |
| `AccountSettings`  | The settings of the account, `AppShell` has them        |
| `AppLogin`         | Asks whether an app may use the account                 |
| `AccountPage`      | The account's settings on their own, for an app         |
| `apiRequest`       | A same-origin JSON or `FormData` request to the backend |
| `ApiError`         | What `apiRequest` throws, with `status` and `message`   |
| `Account`          | The type of what `/v1/account` returns                  |

```tsx
import { FileText } from "@gravity-ui/icons";
import { AppShell, AuthProvider, RequireAuth } from "mre-core/auth";
import { createRoot } from "react-dom/client";

import { NotesPage } from "./notes_page";


const sections = [
  {
    id: "notes",
    label: "Notes",
    icon: <FileText />,
    content: <NotesPage />,
  },
];

createRoot(document.getElementById("root")!).render(
  <AuthProvider appName="Notes">
    <RequireAuth>
      <AppShell sections={sections} />
    </RequireAuth>
  </AuthProvider>,
);
```

`AuthProvider` also shows the notices that you send with HeroUI's `toast`.

If the app keeps something in the browser for the person, give `AuthProvider`
`deleteLocalData` to delete it. It is called when they log out, and when a
different account logs in after a session that ended by itself. The browser
remembers the id of the last account for this, as `last_account_id`.

Give `AuthProvider` the `privacyPath` of the app's privacy policy, such as
`/privacy`, to link it on the sign-up page.

While the address is one of these, `AuthProvider` shows the page of the login
instead of its children. Link to `/login` from the app's own pages:

| Path               | What it does                                 |
| ------------------ | -------------------------------------------- |
| `/login`           | Logs in, then opens the page from before     |
| `/signup`          | Creates an account                           |
| `/confirm-email`   | Asks for the code from the email             |
| `/second-step`     | Asks for a passkey, app or recovery code     |
| `/forgot-password` | Sends a code to reset the password           |
| `/reset-password`  | Takes the code and the new password          |

If the app is below the top of its website, such as at `/admin`, give
`AuthProvider` that `basePath`. The login is then at `/admin/login`.

Give `AppShell` `settings` for the app's own settings, and `banner` for a notice
above the whole page. If the app keeps data outside its database, set
`canDeleteAccount` to `false`, because deleting the account would leave that
data behind. Give `RequireAuth` a `home` page to show visitors instead of the
login.

## Asking for agreement

Put `RequireAgreement` inside `RequireAuth` to ask for agreement to something,
such as the terms of service, and record it with the account:

```tsx
<RequireAgreement
  type="terms"
  version="2026-12-27"
  title="Terms of service"
  description="Read them before you go on."
  details={<Terms />}
  refusal={{
    title: "You need to agree to use Notes",
    description: "You can also log out.",
  }}
>
  <App />
</RequireAgreement>
```

A new `version` asks everybody again. For an agreement that can be withdrawn,
put an `AgreementRow` with the same `type` into the app's settings.

## Logging in to an app

An app on a computer or phone opens `/connect` in the browser to log in. Show
`AppLogin` there, inside `RequireAuth`, with the address that opens the app:

```tsx
<AppLogin appName="Notes" callbackUrl="notes://login" />
```

Show `AccountPage` at `/account` in the same way, so that the app can open it.

## Forwarding requests

The library sends every request to a relative path such as `/v1/login`, so
the app's own host forwards `/v1` to its backend. In development, use Vite's
proxy:

```ts
server: {
  proxy: {
    "/v1": "http://localhost:8000",
  },
},
```

In production, use a route, such as in the app's `vercel.json`. Vercel fills in
the address from the `BACKEND_URL` environment variable. The last route opens
the app at every other path, such as `/login`:

```json
{
  "routes": [
    {
      "src": "/v1/(.*)",
      "dest": "${BACKEND_URL}/v1/$1",
      "env": ["BACKEND_URL"]
    },
    {
      "handle": "filesystem"
    },
    {
      "src": "/(.*)",
      "dest": "/index.html"
    }
  ]
}
```

## Sessions

Logging in sets a `__Host-session` cookie, which is HttpOnly, Secure and
SameSite=Strict. Page scripts cannot read it, and the browser sends it with
every same-origin request, so the library keeps no token in JavaScript. This
is why requests go through the app's own address: the cookie belongs to that
address. Logging out clears it.

In development, open the app on `http://localhost`. Chrome and Firefox treat
it as secure, so they keep the Secure cookie without HTTPS. When a browser
drops the cookie after a login, the login page says so.

## Passkeys

A passkey belongs to one website, so the backend's passkey settings must match
the address of the frontend, which is where the browser creates the passkey.

| Setting          | Production                      | Development             |
| ---------------- | ------------------------------- | ----------------------- |
| `PASSKEY_RP_ID`  | `telemetry.example.com`         | `localhost`             |
| `PASSKEY_ORIGIN` | `https://telemetry.example.com` | `http://localhost:5173` |
