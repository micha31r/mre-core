import { Spinner } from "@heroui/react";
import type { ReactNode } from "react";

import { useAuth } from "./auth_context";
import { AuthScreens } from "./auth_screens";


export function RequireAuth({ children }: { children: ReactNode }) {
  const { account, isLoading, refreshAccount } = useAuth();

  if (isLoading) {
    return (
      <div className="flex justify-center p-8">
        <Spinner />
      </div>
    );
  }

  if (account === null) {
    return <AuthScreens onLoggedIn={refreshAccount} />;
  }

  return children;
}
