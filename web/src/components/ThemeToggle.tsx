"use client";

import { useEffect } from "react";

import { PREFERS_LIGHT as LIGHT, THEME_KEY as KEY } from "@/lib/theme";

function apply(theme: "light" | "dark") {
  document.documentElement.dataset.theme = theme;
}

/**
 * Header button: switches between light and dark and remembers the choice on this device. Until someone uses it,
 * the site follows the device setting, live. Both labels are rendered; CSS shows the one for the current theme,
 * so the server and the browser agree.
 */
export function ThemeToggle() {
  useEffect(() => {
    const media = matchMedia(LIGHT);
    const follow = () => {
      if (!localStorage.getItem(KEY)) apply(media.matches ? "light" : "dark");
    };
    media.addEventListener("change", follow);
    return () => media.removeEventListener("change", follow);
  }, []);

  function toggle() {
    const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
    apply(next);
    try {
      localStorage.setItem(KEY, next);
    } catch {
      // private mode: the switch still works for this page
    }
  }

  return (
    <button type="button" onClick={toggle}
            className="motion-colors inline-flex size-[44px] items-center justify-center rounded-pill text-text-tertiary hover:bg-surface-hover hover:text-text-primary active:bg-surface-card">
      <span className="flex light:hidden">
        <SunIcon /><span className="sr-only">Switch to light theme</span>
      </span>
      <span className="hidden light:flex">
        <MoonIcon /><span className="sr-only">Switch to dark theme</span>
      </span>
    </button>
  );
}

function SunIcon() {
  return (
    <svg aria-hidden viewBox="0 0 24 24" className="size-10" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" />
    </svg>
  );
}

function MoonIcon() {
  return (
    <svg aria-hidden viewBox="0 0 24 24" className="size-10" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
    </svg>
  );
}
