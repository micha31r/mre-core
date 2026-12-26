import { useEffect, useState } from "react";
import type { ReactNode } from "react";

import { useAuth } from "./auth_context";
import { openLogIn } from "./auth_paths";
import { LoadingPage } from "./loading_page";


type RequireAuthProps = {
  // What visitors see, instead of going to the login.
  home?: ReactNode;
  children: ReactNode;
};

export function RequireAuth({ home, children }: RequireAuthProps) {
  const { account, isLoading } = useAuth();

  if (isLoading) {
    return <LoadingPage />;
  }

  if (account !== null) {
    return children;
  }

  return home ?? <LogInFirst />;
}

function LogInFirst() {
  const { basePath } = useAuth();
  const [wantedAddress] = useState(() => {
    const { pathname, search, hash } = window.location;
    return pathname + search + hash;
  });

  useEffect(() => openLogIn(basePath, wantedAddress), [basePath, wantedAddress]);

  return <LoadingPage />;
}
