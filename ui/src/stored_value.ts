import { useSyncExternalStore } from "react";


function subscribe(onChange: () => void) {
  window.addEventListener("storage", onChange);

  return () => {
    window.removeEventListener("storage", onChange);
  };
}

/**
 * A setting that this browser remembers, shared by every component and tab that
 * uses the same key. Saving null removes it.
 */
export function useStoredValue(key: string) {
  const value = useSyncExternalStore(subscribe, () => localStorage.getItem(key));

  function saveValue(newValue: string | null) {
    if (newValue === null) {
      localStorage.removeItem(key);
    } else {
      localStorage.setItem(key, newValue);
    }

    // The browser itself only tells other tabs.
    window.dispatchEvent(new StorageEvent("storage", { key }));
  }

  return [value, saveValue] as const;
}
