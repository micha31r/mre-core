import { Button, Link } from "@heroui/react";
import { useState } from "react";

import { apiRequest } from "./api";
import { useAuth } from "./auth_context";
import { ErrorAlert, useAction } from "./form_helpers";
import { maskEmail } from "./mask_email";
import { ScreenCard } from "./screen_card";


type AppLoginProps = {
  appName: string;

  // The address that opens the app, such as "notes://login".
  callbackUrl: string;
};

/**
 * Asks the logged-in person whether an app may use their account, then opens the
 * app with a code that it exchanges for its own session. The callback address
 * belongs to the page, because one from the link could send the code elsewhere.
 */
export function AppLogin({ appName, callbackUrl }: AppLoginProps) {
  const { account, logOut } = useAuth();
  const submission = useAction();
  const [isAllowed, setIsAllowed] = useState(false);
  const linkQuery = new URLSearchParams(window.location.search);
  const codeChallenge = linkQuery.get("code_challenge");
  const state = linkQuery.get("state");

  if (codeChallenge === null || state === null) {
    return (
      <ScreenCard
        title={`Log in from ${appName}`}
        description={`Open ${appName} and choose Log in.`}
      />
    );
  }

  function allowApp() {
    submission.run(async () => {
      const { code } = await apiRequest<{ code: string }>("POST", "/v1/app_login/start", {
        code_challenge: codeChallenge,
      });
      const callbackQuery = new URLSearchParams({
        code,
        state: state ?? "",
      });
      window.location.assign(`${callbackUrl}?${callbackQuery}`);
      setIsAllowed(true);
    });
  }

  return (
    <ScreenCard
      title="You're logged in"
      description={
        isAllowed
          ? `Go back to the ${appName} app. You can close this page.`
          : `Continue to the ${appName} app as ${account && maskEmail(account.email)}.`
      }
      footer={
        <>
          Not you?
          <Link className="text-sm" onPress={() => submission.run(logOut)}>
            Use another account
          </Link>
        </>
      }
    >
      <ErrorAlert error={submission.error} />
      <Button
        fullWidth
        className="bg-foreground text-background hover:bg-foreground/85"
        isPending={submission.isPending}
        onPress={allowApp}
      >
        Open the {appName} app
      </Button>
    </ScreenCard>
  );
}
