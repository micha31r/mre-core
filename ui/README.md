# Look and page frame

React components that the apps share: the page around an app, the page for
visitors, settings, forms and dialogs. They use HeroUI v3 in gray, in a light
and a dark theme. They know nothing about accounts, so an app can use them
without the [auth library](../auth/web/README.md).

## Adding it to an app

The app needs Vite and Tailwind. The components are TypeScript source with no
build step, so the app's bundler compiles them.

npm only installs packages from GitHub if the app's `.npmrc` allows it:

```ini
allow-git=all
```

```bash
npm install "github:micha31r/mre-core#v0.2.0" react react-dom \
  @heroui/react @heroui/styles @gravity-ui/icons @fontsource-variable/inter
```

In the app's CSS file, import the font and the theme. To change the colours, set
HeroUI's variables after them:

```css
@import "tailwindcss";
@import "@heroui/styles";
@import "@fontsource-variable/inter";
@import "mre-core/theme.css";
```

In `index.html`, give the page HeroUI's background and text colours:

```html
<body class="bg-background text-foreground">
```

Put this into its `<head>`, so that a chosen theme shows while the app loads:

```html
<script>
  const theme = localStorage.getItem("heroui-theme");

  if (theme === "light" || theme === "dark") {
    document.documentElement.className = theme;
    document.documentElement.dataset.theme = theme;
  }
</script>
```

## What it exports

| Name                 | What it is                                         |
| -------------------- | -------------------------------------------------- |
| `AppFrame`           | The page around an app, with a sidebar of sections |
| `PageHeader`         | A page's title, way back and main buttons          |
| `ParentLink`         | The way back to the page above this one            |
| `SettingsSection`    | A titled card for settings                         |
| `SettingsRow`        | One setting in it, with its button or switch       |
| `AppearanceSettings` | The switch for the light and dark theme            |
| `DebugSettings`      | A card with the switch for debug mode              |
| `useDebugMode`       | Whether debug mode is on in this browser           |
| `FormDialog`         | A button, and the form that it opens in a dialog   |
| `Dialog`             | A dialog with anything in it, like a `DialogForm`  |
| `SubmitForm`         | A form with its button and error                   |
| `FormTextField`      | A required text field, with a placeholder          |
| `SixDigitCodeField`  | A field for a code of an authenticator app         |
| `LongCodeField`      | A field for a reset or recovery code               |
| `readField`          | Reads one text field of a submitted form           |
| `useAction`          | Runs a request, with its `isPending` and `error`   |
| `useFormSubmit`      | The same for a form that you build yourself        |
| `ErrorAlert`         | Shows an error, or nothing                         |
| `ScreenCard`         | A card in the middle of an empty page              |
| `HomeLayout`         | The page for visitors, with its `HomeFeature`s     |
| `SiteLayout`         | The same top and end for other pages for visitors  |
| `LinkButton`         | A link that looks like a button                    |
| `HomeList`           | Rows in a `HomeFeature`                            |
| `TypedText`          | Text in a `HomeFeature` that is typed out          |
| `HomeDemoFrame`      | The demo in it, with a tab for each scene          |
| `HomeWindow`         | A window of an app in the demo                     |
| `Logo`               | The logo, still or moving                          |
| `usePageHash`        | What is open, from the `#` in the address          |
| `openPageHash`       | Opens a section, or something inside it            |
| `usePagePath`        | The path in the address, such as `/login`          |
| `openPage`           | Opens another path without loading the app again   |
| `useAppTheme`        | The theme, which `AppFrame` applies                |
| `useStoredValue`     | A setting that this browser remembers              |

```tsx
import { FileText } from "@gravity-ui/icons";
import { AppFrame, AppearanceSettings, PageHeader } from "mre-core/ui";

import { NotesPage } from "./notes_page";


const sections = [
  {
    id: "notes",
    label: "Notes",
    icon: <FileText />,
    content: <NotesPage />,
  },
];

async function logOut() {
  location.href = "/";
}

export function App() {
  return (
    <AppFrame
      appName="Notes"
      userName="Jane"
      onLogOut={logOut}
      sections={sections}
      settings={
        <>
          <PageHeader title="Settings" />
          <AppearanceSettings />
        </>
      }
    />
  );
}
```

`AppFrame` keeps the open section in the page's address, such as `/#notes`. A
section can add what is open inside it, such as `/#notes/42`. Give it `banner`
for a notice above the whole page. It reports a failed `onLogOut` with HeroUI's
`toast`, so show HeroUI's `<Toast.Provider />` next to it.

`HomeDemoFrame` shows the app's own `public/home_backdrop.webp` behind the demo.

## Privacy policy and help

These pages for visitors are in `mre-core/pages`. They need one more package:

```bash
npm install react-markdown
```

| Name          | What it is                                                |
| ------------- | --------------------------------------------------------- |
| `PrivacyPage` | A privacy policy, which the app gives its own facts       |
| `HelpPage`    | Questions and answers, with the contact at the end        |
| `TextPage`    | Any other text, such as the terms of service              |

All take what `SiteLayout` takes, and their text in Markdown:

```tsx
<HelpPage {...SITE} email="help@example.com">
  {helpText}
</HelpPage>
```

`PrivacyPage` follows the template of the Victorian Government. Read it as a
whole with the app's facts in it, because every sentence has to be true for the
app.
