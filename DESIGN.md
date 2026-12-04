# Scorivo — UI design system

Token-driven rules for the predictor's web app, adapted from the Kilnfield Colts FC brand template.
Tokens live in [web/src/app/globals.css](web/src/app/globals.css); this file is the contract they implement.

## 1. Context and goals

**Design intent:** show football probabilities honestly, readably and next to the market's, in a calm interface (dark
or light) where the data is the only loud thing.

- Audience: football fans checking today's matches on their phone; recruiters and reviewers judging the model.
- Surface: a read-only, mobile-first web app (day view of all matches, acca builder, leagues, match detail, track record,
  model card).
- Goals: consistency through tokens, WCAG 2.2 AA, keyboard-first, fast delivery (day view < 2 s on mobile).

## 2. Tokens and foundations

Components must use semantic tokens (Tailwind utilities generated from them). Raw hex, `px` spacing or font sizes in
components are not allowed. Tailwind's default colour, spacing, type, radius and shadow scales are switched off, so an
off-system class produces no CSS.

### Colour

| Token | Value | Utility | Use |
|---|---|---|---|
| `color.text.primary` | `#ece6d8` | `text-text-primary` | Body text, values |
| `color.text.secondary` | `#141414` | `text-text-secondary` | Text on accent, data and status fills (dark in both themes) |
| `color.text.inverse` | `#141414` | `text-text-inverse` | Text on `surface.strong` (inverted chips); also on hover states that turn `surface.strong` |
| `color.text.accent` | `#ff4d1f` | `hover:text-text-accent` | Link hover |
| `color.text.tertiary` | `#a7a194` | `text-text-tertiary` | Labels, captions, metadata |
| `color.surface.base` | `#000000` | `bg-surface-base` | Page |
| `color.surface.raised` | `#ff4d1f` | `bg-surface-raised` | Accent: selected state, primary action, alert badge |
| `color.surface.strong` | `#f6f3ec` | `bg-surface-strong` | Inverted chips, active nav item |
| `color.surface.card` | primary 6% over base | `bg-surface-card` | Cards, panels |
| `color.surface.hover` | primary 11% over base | `bg-surface-hover` | Hover fill |
| `color.border.subtle` / `.strong` | primary 16% / 34% | `border-border-*` | Card edges, controls |
| `color.focus` | `#ff4d1f` | global `:focus-visible` | Focus ring |

Measured contrast on `surface.base`: primary 16.4:1, tertiary 8.0:1, accent 6.2:1. `text.secondary` on accent 5.4:1.

### Light theme

Same roles, overridden on `html[data-theme="light"]` in globals.css. The site follows the device setting until someone
uses the header switch (sun / moon), which saves the choice on that device; a script in `<head>` applies it before
the first paint, so there is no flash. Components never branch on the theme except through the `light:` variant.

| Token | Light value | Contrast |
|---|---|---|
| `text.primary` | `#141414` | 16.6:1 on base |
| `text.tertiary` | `#5c574d` | 6.5:1 on base, 5.7:1 on hover |
| `text.inverse` / `surface.strong` | `#f6f3ec` on `#141414` | 16.6:1 |
| `text.accent`, `focus` | `#c2370f` | 4.9:1 on base (the `#ff4d1f` fill stays: 3.0:1 is too low for text) |
| `surface.base` / `.card` | `#f6f3ec` / `#fdfbf7` | |
| `surface.hover`, `border.subtle` / `.strong` | ink 7% / 14% / 38% over base | |
| `status.good` | `#13932c` | ✓ glyph 4.6:1 |

### Data visualisation (validated)

The brand's grey and cream read as grey in charts (validator: chroma and lightness-band FAIL), so charts use their
own validated series tokens. Validated on `#000000` with the dataviz palette validator: lightness band, chroma, CVD
separation (worst adjacent ΔE 13.8) and contrast all PASS.

| Token | Value | Job |
|---|---|---|
| `color.data.home` | `#ff4d1f` | Home win (brand accent) |
| `color.data.draw` | `#00a888` | Draw |
| `color.data.away` | `#338ced` | Away win |
| `color.data.model` / `.market` | `#ff4d1f` / `#338ced` | Model v bookmaker lines |
| `color.status.good` / `.critical` | `#0aac23` / `#dc3c3d` | Hit / miss marks only, always with ✓ / ✕ |

Light theme: home `#e8461f`, draw `#008f74`, away `#3584de` (model / market follow home / away). Validated on `#fdfbf7`
and `#f6f3ec`: lightness band, chroma, CVD (worst adjacent ΔE 12.0), normal vision (ΔE 18.0) and contrast all PASS;
`text.secondary` on each fill ≥ 4.5:1 for the labels inside probability bars. Chart axis / grid / reference lines are
`--chart-axis`, `--chart-grid`, `--chart-reference` (`#c9c4b8` / `#ebe7de` / `#8f8a7f` in light).

Sequential (heatmap): one hue, `color.data.home` mixed into `surface.card`, capped at 72% so cream labels stay ≥ 4.5:1.
Charts take these as CSS variables (`web/src/components/charts/common.tsx`), so they follow the theme.

### Typography

Family `Reddit Sans, Reddit Sans Fallback, Arial, sans-serif`; base 17px / 25.5px, weight 400; semibold 600 for emphasis.

| Token | Size / line height | Use |
|---|---|---|
| `text-xs` | 14 / 21 | Captions, chip text, table heads |
| `text-sm` | 15 / 22.5 | Secondary text, tables |
| `text-md` | 16 / 24 | (reserved) |
| `text-lg` | 17 / 25.5 | Body (default) |
| `text-xl` | 18 / 27 | Team names, section titles |
| `text-2xl` | 25.5 / 32 | Page titles on mobile |
| `text-4xl` | 28 / 34 | Page titles, stat values (largest size in the system) |

Numbers in columns must use `.tabular`; standalone figures stay proportional.

### Spacing, radius, shadow, motion

| Token | Value | | Token | Value |
|---|---|---|---|---|
| `space.1` | 2px | | `space.7` | 10px |
| `space.2` | 3px | | `space.8` | 12px |
| `space.3` | 4px | | `space.9` | 16px (layout) |
| `space.4` | 6px | | `space.10` | 24px (layout) |
| `space.5` | 8px | | `space.11` | 32px (layout) |
| `space.6` | 8.25px | | `space.12` | 48px (layout) |

- `radius.card` = 18px (brand `radius.xs`) for cards and panels; `radius.pill` = 999px (brand `radius.sm`) for every
  control and chip; `radius.mark` = 4px for data marks only.
- `shadow.ring` (brand `shadow.1`) only on light surfaces; dark surfaces separate with borders. The light theme also
  separates with borders (cards are a shade lighter than the page).
- Motion: `--motion-instant` 300ms for colour changes; `fast` 450ms and `normal` 500ms for larger transitions.
  `prefers-reduced-motion` removes all motion.

## 3. Component rules

Every interactive component must define all seven states. "n/a" is only allowed where the state cannot occur.

| Component | Default | Hover | Focus-visible | Active | Disabled | Loading | Error |
|---|---|---|---|---|---|---|---|
| Match row (link) | transparent on `surface.card` | `surface.hover` | 2px accent ring, 2px offset | `surface.card` | n/a (always navigable) | skeleton rows in `loading.tsx` | no prediction: "No prediction published before kick-off" |
| Date pill (link) | strong border; days with 0 matches subtle border + tertiary text | `surface.hover` | ring | `surface.card` | n/a (empty days stay navigable) | page skeleton | invalid date: not-found page |
| League filter chip (link) | strong border, count in tertiary | `surface.hover` | ring | `surface.card` | n/a | page skeleton | unknown league: not-found page |
| Selected date / chip | date: `surface.raised`, `aria-current="date"`; chip: `surface.strong`, `aria-current="page"` | unchanged | ring | unchanged | n/a | — | — |
| Acca settings disclosure (`<details>`) | card with a one-line summary of the current settings + "Change" pill | `surface.hover` | ring | — | n/a | page skeleton | invalid values fall back to defaults |
| Mode radio / market checkbox (label chip) | subtle border pill, native control in `surface.raised` accent | `surface.hover` | ring on the control | checked: strong border | n/a | — | none selected: all markets |
| League select + Show (track record) | `surface.base` select, strong border; Show = primary button | `surface.hover` | ring | `surface.card` | n/a | page skeleton | unknown league falls back to all leagues |
| Gameweek pill (link) | strong border; finished weeks tertiary | `surface.hover` | ring | `surface.card` | n/a | page skeleton | 404 gameweek: error boundary |
| Prev / Next (link) | strong border | `surface.hover` | ring | `surface.card` | at GW1/GW38: `aria-disabled`, not focusable, 60% opacity | page skeleton | — |
| Main nav / market tabs | tertiary text | `surface.hover` + primary text | ring | `surface.card` | n/a | — | — |
| Selected nav / tab | `surface.strong` (nav), `surface.raised` (tabs), `aria-current="page"` | unchanged | ring | unchanged | n/a | — | — |
| Data table toggle (`<details>`) | strong border pill | `surface.hover` | ring | `surface.card` | n/a | — | — |
| Primary button (Retry) | `surface.raised` | `surface.strong` | ring | `text.tertiary` fill | `border.strong` fill, tertiary text, `not-allowed` | label "Retrying…", disabled | lives inside the error panel |

### Match row

- Anatomy: time column (kick-off · "FT" over kick-off · kick-off over "Pending"), home and away names stacked, score
  column (finished only), then three 1 / X / 2 cells with a decorative hairline bar under them, then ✓/✕ when finished.
- Live states (ESPN, until the verified result arrives): live shows the minute or "HT" over kick-off with a small
  `surface.raised` dot (pulses only under `motion-safe`) and the score in `text.primary`; screen readers hear "Live, 67'"
  and "Live score 2–1". "Postp." / "Aband." / "Canc." / "Susp." / "Delayed" sit over kick-off as `<abbr>` with the
  full word for screen readers; a score at abandonment or suspension is `text.tertiary`. Full time from ESPN looks
  like any finished match, ✓/✕ included. The match page uses chips: `accent` for live, default for the other states,
  plus a line saying the score is from ESPN and when the track record counts it.
- Pages with matches in play or kicking off within 10 minutes refresh themselves every minute while the tab is
  visible; nothing moves otherwise.
- The model's most likely outcome is the `surface.strong` cell. It must never use `surface.raised`, because orange is
  also the home-win data colour.
- Each cell shows the model % and, when a price exists, "mkt N%" underneath. Screen readers hear "Home win 47%, market 44%".
- Finished: the winner's name is semibold, the loser's tertiary; a draw leaves both default.
- Below `md` the cells drop to a full-width second line; names truncate with an ellipsis.
- Rows sit in a `MatchGroup` card: header (eyebrow + title, optional action link), rows divided by `border.subtle`.

### Date strip

- Prev / "Back to today" / Next row, then a scrolling strip of 15 days (selected ± 7), each pill showing weekday, date
  and match count; the selected day is scrolled into view. Today's pill reads "Today".
- Days are UK calendar days; the page says "Times are UK".
- An empty day shows an empty-state panel with a primary link to the next day that has matches.

### League filter

- One scrolling row of chips: "All leagues" then only the leagues with matches that day, each with its count.
  Labels must not wrap (`whitespace-nowrap`).
- Hidden when there is one league or none. Same-named leagues (Championship, League One, League Two) add the country.

### Standings table

- `#`, Team, P, (W, D, L from `sm` up), GD (signed), Pts; abbreviations wrapped in `<abbr title>`.
- Built from results in our data; the section intro must say points deductions are not applied.
- Signed in, the Team cell starts with a follow star (see Follow button).

### Follow button

- A star: outline when not followed, filled `text-accent` when followed. `aria-pressed`, and the accessible name
  includes the team ("Follow Chelsea").
- Two sizes: a 44px icon on league tables; a pill with the words Follow / Following on match pages and the profile.
- Changes show at once and save in the background; a failed save reverts and says why in a `role="status"` line.
- Signed out it is a link to sign-in, never a disabled button.

### Account

- Header: signed out, a **Sign in** pill; signed in, the Google picture (or initial) and first name, linking to
  `/account`. Sign-out lives on the profile, not the header.
- Profile: picture, name, email, chips (Email verified, Member since), **Teams you follow**, and **Your data** (what
  is kept, sign-out). Empty state links to the leagues.

### Probability bar (segmented, home / draw / away)

- 28px tall, 4px corners, 2px surface gap between parts, widths proportional; a zero part draws nothing.
- A part narrower than 12% must not print its label; the bar's accessible name always carries all three values.
- Must be accompanied by the colour key (`OutcomeLegend`) once per view.

### Gameweek navigation

- Used on league pages (`base` = `/leagues/{code}`). Prev / "Gameweek N" (h2) / Next row, then a horizontally
  scrolling strip of every round, the selected round scrolled into view.
- Touch targets must be ≥ 44 × 44px. The strip scrolls by touch or trackpad; every pill is reachable by Tab.
- "Back to current (GW N)" appears only when viewing another round.

### Acca card

- Anatomy: header (eyebrow "Scorivo Acca · {day}", "{n} legs at odds of {x}", status: Pending chip, or ✓ Landed /
  ✕ Lost), four stats (total odds, Scorivo chance with "about 1 in N", bookmaker's chance, real prices "k of n"), then one
  row per leg, then the notes.
- Leg row: time, league + country (eyebrow), the pick (semibold), the match link (with score once played); Scorivo chance
  with "model x% / bookmaker y%" (or "model only"); odds with an `est.` tag when estimated; ✓/✕ when settled.
- Odds must never appear without the chance beside them, and an acca must never appear without the honest check below it
  (the teaser on the day view links to the builder, where the check is).
- Teaser (`AccaTeaser`): one card on the day view: legs, odds, chance, the picks in one truncated line, primary link
  "Open acca builder".

### Honest check (acca backtest)

- Verdict sentence first: "{won} of {n} accas landed ({hit}%). Scorivo expected {x}%, so it was too optimistic / about
  right. Staking 1 unit on each would have lost {u} units ({r}% of what was staked)."
- Four tiles: Landed, Scorivo expected, Bookmaker expected, Return (with the longest losing run).
- Profit chart: one 2px line in `data.model`, zero reference line in `reference`, clean ticks, "Show data table".
- Last 10 accas table, then the scope note (priced legs only; past results don't guarantee future ones).

### Score heatmap

- A real `<table>` with caption, row and column headers; it is its own table view. 7 × 7 (0–6 goals).
- Values < 0.5% print "<1%"; the actual result cell is outlined in `text.primary` with a caption note.

### Charts (rolling log loss, calibration)

- Lines 2px, markers ≥ 10px with a 2px surface ring, hairline solid grid, one y-axis, clean ticks.
- A legend must be shown for ≥ 2 series; each chart must ship a "Show data table" disclosure with every plotted value.
- Hover shows a tooltip card; line charts show a crosshair.

### Page states

- Loading: `loading.tsx` skeletons that match the final layout (`role="status"`, live text "Loading predictions…").
- Error: `error.tsx` panel, `role="alert"`, plain cause, one "Try again" action.
- Empty: "No matches on {day} in the leagues we cover…" with a link to the next matchday / "No matches in this
  gameweek." / "No upcoming fixtures published yet…" / "No bookmaker price yet. Prices usually appear a few days before kick-off."
- Not found: "Page not found" (match, league or date) with links to today's matches and all leagues. Malformed
  URL parameters (422 from the API) are treated as not found.
- Honesty: a day containing walk-forward (backtest) predictions says so above the lists; the match page labels the
  prediction "Walk-forward" or "Published … before kick-off".

## 4. Accessibility acceptance criteria

Each check is pass/fail and must pass before release.

1. **Focus visible:** Tab through every page; every focusable element shows the 2px accent ring. Fail if any stop has no visible ring.
2. **Skip link:** the first Tab stop on every page is "Skip to content" and moves focus to `<main>`.
3. **Keyboard only:** every action (nav, gameweek, market tabs, match cards, data-table toggles, retry) works with Tab, Shift+Tab, Enter or Space. No keyboard traps.
4. **Contrast:** body text ≥ 4.5:1, large text and UI boundaries ≥ 3:1 (verify with axe or a contrast checker). Heatmap labels ≥ 4.5:1 in every cell.
5. **Not colour alone:** hit/miss shows ✓ or ✕; form shows W/D/L letters; outcome colours always come with a legend or labels.
6. **Current location:** the active nav item, gameweek and market tab carry `aria-current="page"`.
7. **Target size:** every pointer target is ≥ 24 × 24px (WCAG 2.5.8); controls in this system are 44px high.
8. **Charts:** each chart has an accessible name and a data table holding every plotted value.
9. **Tables:** every data table has a caption (visible or `sr-only`) and `scope` on header cells.
10. **Reduced motion:** with `prefers-reduced-motion: reduce`, no transition or animation runs.
11. **Zoom and reflow:** at 320px width or 400% zoom, no content is lost and only data tables scroll horizontally.
12. **External links:** links that open a new tab say so to screen readers.

## 5. Content and tone

Concise, confident, plain English. Probabilities as percentages. Odds appear only in the acca builder and its teaser,
always next to the chance of landing.

| Do | Don't |
|---|---|
| "Home win 48% (market 45%)" | "Banker: Home win" |
| "The bookmaker is still ahead by 0.020 log loss." | "Our AI beats the bookies!" |
| "Even the likeliest score happens less than one time in 10." | "Correct score tip: 1-1" |
| "No bookmaker price yet. Prices usually appear a few days before kick-off." | "N/A" |
| "Walk-forward prediction: made with only matches that kicked off before 28 Nov 2026." | "Predicted" (when it was a backtest) |
| "6 legs at odds of 9.99 · Scorivo chance 7.0% (about 1 in 14)" | "10-fold banker acca 🔥" |
| "28 of 418 accas landed. Scorivo expected 10.9%, so it was too optimistic." | "Our accas are smashing it!" |

Every page footer must carry "18+. For information, not advice." and a BeGambleAware.org link. The acca builder also
carries the National Gambling Helpline (0808 8020 133).

## 6. Anti-patterns (prohibited)

- Raw hex, arbitrary `px` spacing or font sizes in components; local one-off overrides of a token.
- `outline: none` or any focus style below 3:1.
- "Tips", "bankers", "locks", "sure thing", affiliate links or sign-up offers.
- Odds without the chance next to them; an acca without its honest check; odds outside the acca builder and teaser.
- Accuracy as the headline metric; hiding a metric that is worse than the market.
- Labelling a backtest prediction as published before kick-off.
- Rainbow or multi-hue heatmaps; dual-axis charts; numbers on every chart point.
- Icon-only or ambiguous actions ("Click here", "More").

## 7. Migration notes from the brand template

- The extracted spacing scale stops at 12px; `space.9`–`space.12` (16–48px) are system layout tokens, not exceptions.
- Brand `radius.xs` / `radius.sm` are exposed as `rounded-card` / `rounded-pill` for readable intent.
- The brand is dark-first; this release ships dark only (`color-scheme: dark`). A light theme needs its own validated data steps.
- Chart colours are a documented extension (section 2); `surface.raised` doubles as `data.home` deliberately.

## 8. QA checklist

- [ ] `npx tsc --noEmit`, `npx eslint src` and `npm run build` pass.
- [ ] No class outside the token set (grep for `#`, `px-[`, `text-[` in components; only documented sizes allowed).
- [ ] All 12 accessibility criteria pass (axe has no serious issues; manual keyboard pass done).
- [ ] Fixtures, match (upcoming and finished), track record (1X2 and a no-market market), model card render at 390px and 1280px.
- [ ] Loading, error (API stopped), empty and not-found states render as specified.
- [ ] Long team names truncate; a 5-match gameweek and a 10-match gameweek both lay out cleanly.
- [ ] Fixtures page loads in under 2 s on a throttled mobile profile.
- [ ] Footer disclaimer and BeGambleAware link present on every page.
