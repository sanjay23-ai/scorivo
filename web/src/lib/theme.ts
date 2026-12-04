/** Theme choice: "light" | "dark" saved on this device under THEME_KEY; none saved means follow the device. */
export const THEME_KEY = "theme";
export const PREFERS_LIGHT = "(prefers-color-scheme: light)";

/** Runs in <head> before the page paints: the saved choice, else the device setting. Dark if storage is blocked. */
export const THEME_SCRIPT = `try{var t=localStorage.getItem("${THEME_KEY}");if(t!=="light"&&t!=="dark")t=matchMedia("${PREFERS_LIGHT}").matches?"light":"dark";document.documentElement.dataset.theme=t}catch(e){}`;
