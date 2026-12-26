import { useSyncExternalStore } from "react";


function subscribe(onChange: () => void) {
  window.addEventListener("popstate", onChange);

  return () => {
    window.removeEventListener("popstate", onChange);
  };
}

/**
 * The path of the open page, such as /login.
 */
export function usePagePath(): string {
  return useSyncExternalStore(
    subscribe,
    () => window.location.pathname.replace(/\/+$/, "") || "/",
  );
}

type OpenPageOptions = {
  // Leaves out the page that is open now when the person goes back.
  replaces?: boolean;

  // Kept in window.history.state, which a reload keeps too. Not for secrets.
  state?: unknown;
};

/**
 * Opens a page of the app without loading the app again.
 */
export function openPage(address: string, { replaces, state = null }: OpenPageOptions = {}) {
  const isOpen = new URL(address, window.location.href).href === window.location.href;

  if (replaces || isOpen) {
    window.history.replaceState(state, "", address);
  } else {
    window.history.pushState(state, "", address);
  }

  // The browser only sends this when the person goes back or forward.
  window.dispatchEvent(new PopStateEvent("popstate", { state }));
  window.scrollTo(0, 0);
}
