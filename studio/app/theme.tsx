"use client";

import { useEffect, useState } from "react";
import { Icon } from "./icons";

export const THEME_KEY = "raugen-theme";

export type Theme = "dark" | "light";

export function readTheme(): Theme {
  return document.documentElement.dataset.theme === "light" ? "light" : "dark";
}

export function applyTheme(theme: Theme) {
  document.documentElement.dataset.theme = theme;
  document.documentElement.style.colorScheme = theme;
}

export function useTheme(): Theme {
  const [theme, setTheme] = useState<Theme>("dark");
  useEffect(() => {
    const sync = () => setTheme(readTheme());
    sync();
    window.addEventListener("raugen-theme", sync);
    return () => window.removeEventListener("raugen-theme", sync);
  }, []);
  return theme;
}

export function ThemeToggle() {
  const theme = useTheme();
  return (
    <button
      type="button"
      className="theme-toggle"
      aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
      title={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
      onClick={() => {
        const next = theme === "dark" ? "light" : "dark";
        try {
          localStorage.setItem(THEME_KEY, next);
        } catch {
          /* Theme still works when storage is unavailable. */
        }
        applyTheme(next);
        window.dispatchEvent(new Event("raugen-theme"));
      }}
    >
      <Icon name={theme === "dark" ? "sun" : "moon"} size={16} />
    </button>
  );
}
