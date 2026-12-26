import { createContext, useContext } from "react";

import type { Account } from "./api";


type AuthState = {
  appName: string;
  basePath: string;
  privacyPath?: string;
  account: Account | null;
  isLoading: boolean;
  refreshAccount: () => Promise<Account | null>;
  logOut: () => Promise<void>;
};

export const AuthContext = createContext<AuthState | null>(null);

export function useAuth(): AuthState {
  const authState = useContext(AuthContext);

  if (authState === null) {
    throw new Error("useAuth needs an AuthProvider around the component.");
  }

  return authState;
}
