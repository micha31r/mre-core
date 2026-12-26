import { openPage } from "../../../ui/src";
import { useAuth } from "./auth_context";


const AUTH_PAGES = [
  "login",
  "signup",
  "confirm-email",
  "second-step",
  "forgot-password",
  "reset-password",
] as const;

export type AuthPageName = (typeof AUTH_PAGES)[number];

// Names the page of the app that the person wanted before the login.
const NEXT_PARAMETER = "next";

/**
 * Which page of this library a path belongs to, or null for a page of the app.
 */
export function findAuthPage(path: string, basePath: string): AuthPageName | null {
  return AUTH_PAGES.find((page) => path === `${basePath}/${page}`) ?? null;
}

export function getHomePath(basePath: string): string {
  return basePath === "" ? "/" : basePath;
}

/**
 * Opens the login, which comes back to `wantedAddress`.
 */
export function openLogIn(basePath: string, wantedAddress: string) {
  const isHome = wantedAddress === getHomePath(basePath);
  const query = isHome ? "" : `?${new URLSearchParams({ [NEXT_PARAMETER]: wantedAddress })}`;
  openPage(`${basePath}/login${query}`, { replaces: true });
}

/**
 * Whether an address is a page of the app itself, and not of the rest of its website.
 */
function isInApp(url: URL, basePath: string): boolean {
  return url.origin === window.location.origin && `${url.pathname}/`.startsWith(`${basePath}/`);
}

/**
 * Opens what a link leads to.
 */
export function openAddress(address: string, basePath: string) {
  const url = new URL(address, window.location.href);

  if (isInApp(url, basePath)) {
    openPage(url.href);
  } else {
    window.location.assign(url);
  }
}

/**
 * Where to go after the login. Anyone can make a link to the login, so this never leads out
 * of the app.
 */
export function readNextAddress(basePath: string): string {
  const { origin, search } = window.location;
  const next = new URLSearchParams(search).get(NEXT_PARAMETER);

  if (next !== null && URL.canParse(next, origin)) {
    const url = new URL(next, origin);

    if (isInApp(url, basePath) && findAuthPage(url.pathname, basePath) === null) {
      // Leaves out a user name, because no request works on a page that has one.
      return origin + url.pathname + url.search + url.hash;
    }
  }

  return getHomePath(basePath);
}

export type OpenAuthPage = (page: AuthPageName, state?: PageState) => void;

// What a page hands to the next one. A reload keeps it, and nobody else sees it.
export type PageState = {
  email?: string;
  notice?: string;
};

export function readPageState(): PageState {
  return window.history.state ?? {};
}

export function useAuthPaths() {
  const { basePath } = useAuth();

  function getAuthPath(page: AuthPageName): string {
    return `${basePath}/${page}${window.location.search}`;
  }

  const openAuthPage: OpenAuthPage = (page, state) => {
    openPage(getAuthPath(page), { state });
  };

  return { getAuthPath, openAuthPage };
}
