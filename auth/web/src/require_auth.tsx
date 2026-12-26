import { Spinner } from "@heroui/react";
import type { ReactNode } from "react";

import { openPageHash, usePageHash } from "../../../ui/src";
import { useAuth } from "./auth_context";
import { AuthScreens } from "./auth_screens";


const LOG_IN_HASH = "log-in";

export function openLogIn() {
  openPageHash(LOG_IN_HASH);
}

type RequireAuthProps = {
  // What visitors see first, instead of the login screen. It calls openLogIn.
  home?: ReactNode;
  children: ReactNode;
};

export function RequireAuth({ home, children }: RequireAuthProps) {
  const { account, isLoading } = useAuth();
  const pageHash = usePageHash();

  if (isLoading) {
    return (
      <div className="flex min-h-dvh items-center justify-center">
        <Spinner color="current" aria-label="Loading" />
      </div>
    );
  }

  if (account !== null) {
    return children;
  }

  if (home !== undefined && pageHash !== LOG_IN_HASH) {
    return home;
  }

  return <AuthScreens />;
}
