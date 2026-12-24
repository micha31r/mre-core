# Auth screens

React screens for the auth library in `auth/lib`: logging in, signing up,
the second step, password resets and account settings. They use HeroUI v3
with its default look. The package is TypeScript source with no build step,
so the app's bundler compiles it.

## What it exports

| Name              | What it is                                              |
| ----------------- | ------------------------------------------------------- |
| `AuthProvider`    | Loads the account from `/v1/account` and shares it      |
| `useAuth`         | `account`, `isLoading`, `refreshAccount` and `logOut`   |
| `RequireAuth`     | The login screens when logged out, else its children    |
| `AccountSettings` | Password, email, second steps and logging out           |
| `AppLogin`        | Asks whether an app may use the account                 |
| `apiRequest`      | A same-origin JSON or `FormData` request to the backend |
| `ApiError`        | What `apiRequest` throws, with `status` and `message`   |
| `Account`         | The type of what `/v1/account` returns                  |

```tsx
import { AccountSettings, AuthProvider, RequireAuth } from "@mre/auth-web";
import { createRoot } from "react-dom/client";


createRoot(document.getElementById("root")!).render(
  <AuthProvider>
    <RequireAuth>
      <AccountSettings />
    </RequireAuth>
  </AuthProvider>,
);
```

## Logging in to an app

An app on a computer or phone opens `/connect` in the browser to log in. Show
`AppLogin` there, inside `RequireAuth`, with the address that opens the app:

```tsx
<AppLogin appName="Notes" callbackUrl="notes://login" />
```

## Adding it to an app in this repo

Add it to the app's `package.json`, with the packages it uses:

```json
"@mre/auth-web": "file:../../auth/web"
```

```bash
npm install react react-dom @heroui/react @heroui/styles \
  @simplewebauthn/browser qrcode.react
```

npm links the folder, so the library's imports must resolve from the app's
`node_modules`. Set `preserveSymlinks` in two places:

| File             | Setting                                       |
| ---------------- | --------------------------------------------- |
| `vite.config.ts` | `resolve: { preserveSymlinks: true }`         |
| `tsconfig.json`  | `"preserveSymlinks": true` in compilerOptions |

In `vite.config.ts`, also list the library's packages in `resolve.dedupe`, so
the page loads one React even when `auth/web` has its own `node_modules`, and
exclude the library from `optimizeDeps`, so edits to it show without a restart:

```ts
resolve: {
  preserveSymlinks: true,
  dedupe: [
    "react",
    "react-dom",
    "@heroui/react",
    "@simplewebauthn/browser",
    "qrcode.react",
  ],
},
optimizeDeps: {
  exclude: ["@mre/auth-web"],
},
```

Tailwind only builds the classes it finds, so point it at the library in the
app's CSS file. The `@source` path is relative to that file, here
`src/index.css`:

```css
@import "tailwindcss";
@import "@heroui/styles";
@source "../../../auth/web/src";
```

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

In production, use a rewrite in the app's `vercel.json`:

```json
{
  "rewrites": [
    {
      "source": "/v1/:path*",
      "destination": "https://api.example.com/v1/:path*"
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
