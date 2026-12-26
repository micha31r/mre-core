import { useLayoutEffect, useSyncExternalStore } from "react";

import { useStoredValue } from "./stored_value";


const darkMode = matchMedia("(prefers-color-scheme: dark)");

function subscribe(onChange: () => void) {
  darkMode.addEventListener("change", onChange);

  return () => {
    darkMode.removeEventListener("change", onChange);
  };
}

/**
 * Shows the chosen theme: "light", "dark", or "system" to follow the computer. HeroUI's
 * useTheme does not tell the other components that use it about a change.
 */
export function useAppTheme() {
  const [storedTheme, setTheme] = useStoredValue("heroui-theme");
  const isSystemDark = useSyncExternalStore(subscribe, () => darkMode.matches);
  const theme = storedTheme ?? "system";
  const isDark = theme === "system" ? isSystemDark : theme === "dark";

  useLayoutEffect(() => {
    const { classList, dataset } = document.documentElement;
    classList.toggle("dark", isDark);
    classList.toggle("light", !isDark);
    dataset.theme = isDark ? "dark" : "light";
  }, [isDark]);

  return { theme, setTheme };
}
