const UK = "Europe/London";

export const pct = (p: number | null | undefined, digits = 0) =>
  p == null ? "–" : `${(p * 100).toFixed(digits)}%`;

export const num = (v: number | null | undefined, digits = 2) => (v == null ? "–" : v.toFixed(digits));

/** Signed percentage-point difference, e.g. "+3 pts". */
export const pts = (a: number, b: number) => {
  const d = Math.round((a - b) * 100);
  return `${d > 0 ? "+" : d < 0 ? "−" : "±"}${Math.abs(d)} pts`;
};

export const kickoffTime = (iso: string) =>
  new Intl.DateTimeFormat("en-GB", { timeZone: UK, hour: "2-digit", minute: "2-digit" }).format(new Date(iso));

export const kickoffDay = (iso: string) =>
  new Intl.DateTimeFormat("en-GB", { timeZone: UK, weekday: "long", day: "numeric", month: "long" }).format(
    new Date(iso),
  );

export const shortDate = (iso: string) =>
  new Intl.DateTimeFormat("en-GB", { timeZone: UK, day: "numeric", month: "short", year: "numeric" }).format(
    new Date(iso),
  );

export const dayKey = (iso: string) =>
  new Intl.DateTimeFormat("en-CA", { timeZone: UK, year: "numeric", month: "2-digit", day: "2-digit" }).format(
    new Date(iso),
  );

export const OUTCOME_LABEL = { home: "Home win", draw: "Draw", away: "Away win" } as const;

const PICK = ["home", "draw", "away"] as const;

/** The model's most likely outcome. */
export function topPick(p: { p_home: number; p_draw: number; p_away: number }) {
  const v = [p.p_home, p.p_draw, p.p_away];
  return PICK[v.indexOf(Math.max(...v))];
}

export const weekdayShort = (isoDate: string) =>
  new Intl.DateTimeFormat("en-GB", { weekday: "short", timeZone: "UTC" }).format(new Date(`${isoDate}T12:00:00Z`));

export const dayMonth = (isoDate: string) =>
  new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(`${isoDate}T12:00:00Z`));

export const longDate = (isoDate: string) =>
  new Intl.DateTimeFormat("en-GB", { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" }).format(
    new Date(`${isoDate}T12:00:00Z`),
  );

export const addDays = (isoDate: string, n: number) => {
  const d = new Date(`${isoDate}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
};

/** "Sat 5 Dec", UK time. */
export const kickoffShort = (iso: string) =>
  new Intl.DateTimeFormat("en-GB", { timeZone: UK, weekday: "short", day: "numeric", month: "short" }).format(new Date(iso));
