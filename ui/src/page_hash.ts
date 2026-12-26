import { useSyncExternalStore } from "react";


function subscribe(onChange: () => void) {
  window.addEventListener("hashchange", onChange);

  // openPage changes the hash without a hashchange.
  window.addEventListener("popstate", onChange);

  return () => {
    window.removeEventListener("hashchange", onChange);
    window.removeEventListener("popstate", onChange);
  };
}

/**
 * What follows the # in the page's address: the open section, and anything that is
 * open inside it, such as projects/<id>.
 */
export function usePageHash(): string {
  return useSyncExternalStore(subscribe, () => window.location.hash.slice(1));
}

export function openPageHash(hash: string) {
  window.location.hash = hash;
  window.scrollTo(0, 0);
}
