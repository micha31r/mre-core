import type { ReactNode } from "react";

import { AppFrame } from "../../../ui/src";
import type { AppSection } from "../../../ui/src";
import { AccountSettings } from "./account_settings";
import { useAuth } from "./auth_context";
import { maskEmail } from "./mask_email";


type AppShellProps = {
  sections: AppSection[];

  // The app's own part of the settings page.
  settings?: ReactNode;

  // A notice above the whole page.
  banner?: ReactNode;
};

/**
 * The AppFrame of someone who logged in to an account.
 */
export function AppShell({ sections, settings, banner }: AppShellProps) {
  const { appName, account, logOut } = useAuth();

  return (
    <AppFrame
      appName={appName}
      userName={account ? maskEmail(account.email) : ""}
      onLogOut={logOut}
      sections={sections}
      settings={<AccountSettings>{settings}</AccountSettings>}
      banner={banner}
    />
  );
}
