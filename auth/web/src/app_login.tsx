import { Button } from "@heroui/react";
import { useState } from "react";

import { apiRequest } from "./api";
import { useAuth } from "./auth_context";
import { ErrorAlert, SuccessAlert, useFormSubmission } from "./form_helpers";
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
  const submission = useFormSubmission();
  const [isAllowed, setIsAllowed] = useState(false);
  const linkQuery = new URLSearchParams(window.location.search);
  const codeChallenge = linkQuery.get("code_challenge");
  const state = linkQuery.get("state");

  if (codeChallenge === null || state === null) {
    return (
      <ScreenCard title={`Log in from ${appName}`}>
        <p>Open {appName} on your computer and choose Log in there.</p>
      </ScreenCard>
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
      title={`Log in to ${appName}?`}
      description={`${appName} will use the account ${account?.email}.`}
    >
      <SuccessAlert message={isAllowed ? `Go back to ${appName}. You can close this page.` : null} />
      <ErrorAlert error={submission.error} />
      <div className="flex flex-wrap gap-2">
        <Button isPending={submission.isPending} onPress={allowApp}>
          Log in to {appName}
        </Button>
        <Button variant="ghost" onPress={() => submission.run(logOut)}>
          Use another account
        </Button>
      </div>
    </ScreenCard>
  );
}
