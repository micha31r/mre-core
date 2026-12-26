# Auth screens

React screens for the auth library in `auth/lib`: logging in, signing up,
the second step, password resets and account settings. They use HeroUI v3
in gray and one pink, in a light and a dark theme. The package is
TypeScript source with no build step, so the app's bundler compiles it.

## What it exports

| Name              | What it is                                              |
| ----------------- | ------------------------------------------------------- |
| `AuthProvider`    | Loads the account from `/v1/account` and shares it      |
| `useAuth`         | The account, the app's name, `logOut` and the theme     |
| `RequireAuth`     | The login screens when logged out, else its children    |
| `openLogIn`       | Opens the login screen from the `home` of `RequireAuth` |
| `AppShell`        | The page around the app, with a sidebar of its sections |
| `PageHeader`      | A page's title, description and main button             |
| `AccountSettings` | The account and the theme, `AppShell` has it            |
| `SettingsSection` | A titled card for the app's own settings                |
| `SettingsRow`     | One setting in it, with its button or switch            |
| `DebugSettings`   | A card with the switch for debug mode                   |
| `useDebugMode`    | Whether debug mode is on in this browser                |
| `useStoredValue`  | A setting that this browser remembers                   |
| `usePageHash`     | What is open, from the `#` in the page's address        |
| `openPageHash`    | Opens a section, or something inside it                 |
| `HomeLayout`      | The page for visitors, with a `HomeFeature` per example |
| `HomeList`        | Rows in a `HomeFeature`                                 |
| `TypedText`       | Text in a `HomeFeature` that is typed out               |
| `HomeDemoFrame`   | The demo in it, with a tab for each scene               |
| `HomeWindow`      | A window of an app in the demo                          |
| `AppLogin`        | Asks whether an app may use the account                 |
| `AccountPage`     | The account's settings on their own, for an app         |
| `FormDialog`      | A button, and the form that it opens in a dialog        |
| `apiRequest`      | A same-origin JSON or `FormData` request to the backend |
| `ApiError`        | What `apiRequest` throws, with `status` and `message`   |
| `Account`         | The type of what `/v1/account` returns                  |
| `readField`       | Reads one text field of a submitted form                |
| `useAction`       | Runs a request, with its `isPending` and `error`        |
| `ErrorAlert`      | Shows an error, or nothing                              |

```tsx
import { FileText } from "@gravity-ui/icons";
import { AppShell, AuthProvider, RequireAuth } from "@mre/auth-web";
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

`AppShell` keeps the open section in the page's address, such as `/#notes`. A
section can add what is open inside it, such as `/#notes/42`. Give `AppShell`
`settings` for the app's own settings, and `banner` for a notice above the whole
page. Give `RequireAuth` a `home` page to show visitors before the login screen.

## Logging in to an app

An app on a computer or phone opens `/connect` in the browser to log in. Show
`AppLogin` there, inside `RequireAuth`, with the address that opens the app:

```tsx
<AppLogin appName="Notes" callbackUrl="notes://login" />
```

Show `AccountPage` at `/account` in the same way, so that the app can open it.

## Adding it to an app in this repo

Add it to the app's `package.json`, with the packages it uses:

```json
"@mre/auth-web": "file:../../auth/web"
```

```bash
npm install react react-dom @heroui/react @heroui/styles \
  @gravity-ui/icons @fontsource-variable/inter @simplewebauthn/browser \
  qrcode.react
```

npm links the folder, so the library's imports must resolve from the app's
`node_modules`. In `tsconfig.json`, set `"preserveSymlinks": true` in
`compilerOptions`. In `vite.config.ts`, list the library's packages:

```ts
resolve: {
  dedupe: [
    "react",
    "react-dom",
    "@gravity-ui/icons",
    "@heroui/react",
    "@simplewebauthn/browser",
    "qrcode.react",
  ],
},
```

In the app's CSS file, import the font and the theme. To change the colours, set
HeroUI's variables after them:

```css
@import "tailwindcss";
@import "@heroui/styles";
@import "@fontsource-variable/inter";
@import "@mre/auth-web/theme.css";
```

In `index.html`, give the page HeroUI's background and text colours:

```html
<body class="bg-background text-foreground">
```

Copy the `<script>` from `transcription/web/index.html` into its `<head>`. It
shows a chosen theme while the app loads, and an icon that suits the browser.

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

## Using it in other repos

Install it from Git with pnpm, then add the packages it uses, as above:

```bash
pnpm add "github:micha31r/mre-core#path:auth/web"
```

Or copy this folder into the repo and add it with a `file:` path, as above.
In both cases, add an `@source` line that points at its `src` folder, such as
`node_modules/@mre/auth-web/src` for an installed copy.
