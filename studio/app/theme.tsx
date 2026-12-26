"use client";

import { useEffect, useState } from "react";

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
      onClick={() => {
        const next = theme === "dark" ? "light" : "dark";
        localStorage.setItem(THEME_KEY, next);
        applyTheme(next);
        window.dispatchEvent(new Event("raugen-theme"));
      }}
    >
      {theme === "dark" ? "Light" : "Dark"}
    </button>
  );
}
