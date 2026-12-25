import type { ReactNode } from "react";

import { useAuth } from "./auth_context";
import { AuthScreens } from "./auth_screens";
import { Logo } from "./logo";


export function RequireAuth({ children }: { children: ReactNode }) {
  const { account, isLoading } = useAuth();

  if (isLoading) {
    return (
      <div
        role="status"
        aria-label="Loading"
        className="flex min-h-dvh items-center justify-center"
      >
        <Logo isLoading className="size-14" />
      </div>
    );
  }

  if (account === null) {
    return <AuthScreens />;
  }

  return children;
}
