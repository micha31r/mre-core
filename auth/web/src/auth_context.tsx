import { Toast, useTheme } from "@heroui/react";
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import type { ReactNode } from "react";

import { ApiError, apiRequest, onUnauthorized } from "./api";
import type { Account } from "./api";


type AuthState = {
  appName: string;
  account: Account | null;
  isLoading: boolean;
  refreshAccount: () => Promise<Account | null>;
  logOut: () => Promise<void>;

  // "light", "dark", or "system" to follow the computer.
  theme: string;
  setTheme: (theme: string) => void;
};

const AuthContext = createContext<AuthState | null>(null);

function isLoggedOutError(error: unknown): boolean {
  return error instanceof ApiError && error.status === 401;
}

type AuthProviderProps = {
  appName: string;

  // Deletes what the app keeps in the browser for the person.
  onLogOut?: () => void;
  children: ReactNode;
};

export function AuthProvider({ appName, onLogOut, children }: AuthProviderProps) {
  const { theme, setTheme } = useTheme();
  const [account, setAccount] = useState<Account | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const refreshAccount = useCallback(async () => {
    try {
      const loadedAccount = await apiRequest<Account>("GET", "/v1/account");
      setAccount(loadedAccount);
      return loadedAccount;
    } catch (error) {
      if (!isLoggedOutError(error)) {
        throw error;
      }

      setAccount(null);
      return null;
    } finally {
      setIsLoading(false);
    }
  }, []);

  const logOut = useCallback(async () => {
    try {
      await apiRequest("POST", "/v1/logout");
    } catch (error) {
      if (!isLoggedOutError(error)) {
        throw error;
      }
    }

    onLogOut?.();
    setAccount(null);
  }, [onLogOut]);

  useEffect(() => {
    // When the backend cannot be reached, the log in screen shows, and logging in
    // reports the error.
    refreshAccount().catch(() => {
      setAccount(null);
    });
  }, [refreshAccount]);

  useEffect(() => {
    // A 401 also comes back for a wrong password, so the account is loaded again
    // to find out whether the session really ended.
    const stopListening = onUnauthorized(() => {
      refreshAccount().catch(() => {});
    });

    return stopListening;
  }, [refreshAccount]);

  const authState: AuthState = {
    appName,
    account,
    isLoading,
    refreshAccount,
    logOut,
    theme,
    setTheme,
  };

  return (
    <AuthContext value={authState}>
      <Toast.Provider />
      {children}
    </AuthContext>
  );
}

export function useAuth(): AuthState {
  const authState = useContext(AuthContext);

  if (authState === null) {
    throw new Error("useAuth needs an AuthProvider around the component.");
  }

  return authState;
}
