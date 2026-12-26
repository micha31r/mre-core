# Auth screens

React screens for the auth library in `auth/lib`: logging in, signing up,
the second step, password resets and account settings. They have the look and
the page frame of [`ui/`](../../ui/README.md).

## Adding it to an app

Add [`ui/`](../../ui/README.md#adding-it-to-an-app) first. It is in the same
package, so the screens only need two more packages:

```bash
npm install @simplewebauthn/browser qrcode.react
```

## What it exports

| Name              | What it is                                              |
| ----------------- | ------------------------------------------------------- |
| `AuthProvider`    | Loads the account from `/v1/account` and shares it      |
| `useAuth`         | The account, the app's name and `logOut`                |
| `RequireAuth`     | The login screens when logged out, else its children    |
| `openLogIn`       | Opens the login screen from the `home` of `RequireAuth` |
| `AppShell`        | The `AppFrame` of `ui`, with the account's settings     |
| `AccountSettings` | The settings of the account, `AppShell` has them        |
| `AppLogin`        | Asks whether an app may use the account                 |
| `AccountPage`     | The account's settings on their own, for an app         |
| `apiRequest`      | A same-origin JSON or `FormData` request to the backend |
| `ApiError`        | What `apiRequest` throws, with `status` and `message`   |
| `Account`         | The type of what `/v1/account` returns                  |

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

`AuthProvider` also shows the notices that you send with HeroUI's `toast`. Give
it `onLogOut` to delete what the app keeps in the browser for the person.

Give `AppShell` `settings` for the app's own settings, and `banner` for a notice
above the whole page. If the app keeps data outside its database, set
`canDeleteAccount` to `false`, because deleting the account would leave that
data behind. Give `RequireAuth` a `home` page to show visitors before the login
screen.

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
the address from the `BACKEND_URL` environment variable:

```json
{
  "routes": [
    {
      "src": "/v1/(.*)",
      "dest": "${BACKEND_URL}/v1/$1",
      "env": ["BACKEND_URL"]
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
drops the cookie after a login, the login screen says so.

## Passkeys

A passkey belongs to one website, so the backend's passkey settings must match
the address of the frontend, which is where the browser creates the passkey.

| Setting          | Production                      | Development             |
| ---------------- | ------------------------------- | ----------------------- |
| `PASSKEY_RP_ID`  | `telemetry.example.com`         | `localhost`             |
| `PASSKEY_ORIGIN` | `https://telemetry.example.com` | `http://localhost:5173` |
