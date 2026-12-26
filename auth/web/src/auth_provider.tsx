import { RouterProvider, Toast } from "@heroui/react";
import { useCallback, useEffect, useState } from "react";
import type { ReactNode } from "react";

import { useAppTheme, usePagePath } from "../../../ui/src";
import { ApiError, apiRequest, onUnauthorized } from "./api";
import type { Account } from "./api";
import { AuthContext } from "./auth_context";
import { AuthPages } from "./auth_pages";
import { findAuthPage, openAddress } from "./auth_paths";


function isLoggedOutError(error: unknown): boolean {
  return error instanceof ApiError && error.status === 401;
}

type AuthProviderProps = {
  appName: string;

  // Where the app is, such as "/admin", if it is not at the top of its website.
  basePath?: string;

  // Deletes what the app keeps in the browser for the person.
  onLogOut?: () => void;
  children: ReactNode;
};

/**
 * Shares the account with the app, and shows the pages of the login in its place while one
 * of them is open.
 */
export function AuthProvider({
  appName,
  basePath = "",
  onLogOut,
  children,
}: AuthProviderProps) {
  useAppTheme();
  const authPage = findAuthPage(usePagePath(), basePath);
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

    // Forgets which section was open.
    window.history.replaceState(null, "", window.location.pathname + window.location.search);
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

  // Leaving the app loads the next page, so the app can ask before something is lost.
  function openLink(address: string) {
    if (account === null) {
      openAddress(address, basePath);
    } else {
      window.location.assign(address);
    }
  }

  return (
    <RouterProvider navigate={openLink}>
      <AuthContext
        value={{ appName, basePath, account, isLoading, refreshAccount, logOut }}
      >
        <Toast.Provider />
        {authPage === null ? children : <AuthPages page={authPage} />}
      </AuthContext>
    </RouterProvider>
  );
}
