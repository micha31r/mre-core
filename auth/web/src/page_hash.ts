import { useSyncExternalStore } from "react";


function subscribe(onChange: () => void) {
  window.addEventListener("hashchange", onChange);

  return () => {
    window.removeEventListener("hashchange", onChange);
  };
}

/**
 * What follows the # in the page's address, which names the open section.
 */
export function usePageHash(): string {
  return useSyncExternalStore(subscribe, () => window.location.hash.slice(1));
}

export function openPageHash(hash: string) {
  window.location.hash = hash;
  window.scrollTo(0, 0);
}
