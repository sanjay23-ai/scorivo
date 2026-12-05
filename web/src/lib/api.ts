import { connection } from "next/server";

// Typed client for the FastAPI service. Pages are server components; the browser never talks to the API directly.
const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000";

export type LeagueMeta = { code: string; name: string; country: string; has_gameweeks: boolean };
export type Team = { id: string; name: string; short: string };
export type Score = { home: number; away: number; ht_home: number; ht_away: number };
export type ScoreProb = { home: number; away: number; p: number };

export type Prediction = {
  source: "live" | "backtest";
  model_version: string;
  as_of: string;
  p_home: number;
  p_draw: number;
  p_away: number;
  xg_home: number;
  xg_away: number;
  xg_total: number;
  p_over25: number;
  p_btts: number;
  most_likely_score: ScoreProb;
};

/** From ESPN, until football-data.co.uk publishes the result. Display only: never used to score the model. */
export type LiveState = "live" | "finished" | "postponed" | "abandoned" | "cancelled" | "suspended" | "delayed";
export type Live = { state: LiveState; detail: string; score: { home: number; away: number } | null };

export type Market = { is_closing: boolean; p_home?: number; p_draw?: number; p_away?: number; p_over25?: number };

export type MatchCard = {
  id: string;
  league: LeagueMeta;
  kickoff: string;
  gameweek: number | null;
  status: "scheduled" | "finished" | "awaiting_result";
  home: Team;
  away: Team;
  score: Score | null;
  result: "H" | "D" | "A" | null;
  prediction: Prediction | null;
  market: Market | null;
  disagreement: { selection: "home" | "draw" | "away"; points: number } | null;
  live: Live | null;
};

export type DayView = {
  date: string;
  today: string;
  league: string | null;
  days: { date: string; count: number }[];
  total: number;
  available_leagues: (LeagueMeta & { count: number })[];
  leagues: (LeagueMeta & { matches: MatchCard[] })[];
};

export type Gameweek = { gameweek: number; status: "finished" | "upcoming" | "in_progress"; first_kickoff: string };

export type Summary = { n: number; log_loss: number; brier: number; accuracy: number; rps?: number };
export type LeagueBacktest = {
  name: string;
  country: string;
  "1x2": { model: Summary; bookmaker?: Summary } | null;
  ou25: { model: Summary; bookmaker?: Summary } | null;
  seasons: { season: string; n: number; model_log_loss: number; bookmaker_log_loss: number | null }[];
};

export type Standing = {
  position: number;
  team: Team;
  played: number;
  won: number;
  drawn: number;
  lost: number;
  goals_for: number;
  goals_against: number;
  goal_difference: number;
  points: number;
};

export type LeagueDetail = {
  league: LeagueMeta;
  season: string;
  standings: Standing[];
  backtest: LeagueBacktest | null;
  // leagues with a full schedule
  gameweek?: number;
  current_gameweek?: number;
  gameweeks?: Gameweek[];
  matches?: MatchCard[];
  // leagues without one
  upcoming?: MatchCard[];
  recent?: MatchCard[];
};

export type LeagueSummary = LeagueMeta & {
  next_kickoff: string | null;
  matches_next_7_days: number;
  backtest: { n: number; model_log_loss: number; bookmaker_log_loss: number | null } | null;
};

type Half = { xg_home: number; xg_away: number; xg: number; over05: number; over15: number };

export type TeamFeatures = {
  form: ("W" | "D" | "L")[];
  matches_played: number;
  elo: number;
  promoted: boolean;
  points_per_game_5?: number;
  goals_for_5?: number | null;
  goals_against_5?: number | null;
  xg_for_5?: number | null;
  xg_against_5?: number | null;
  shots_on_target_for_5?: number | null;
  shots_on_target_against_5?: number | null;
  rest_days?: number;
};

export type MatchDetail = MatchCard & {
  features: { home: TeamFeatures; away: TeamFeatures; elo_diff: number; elo_home_win_expectancy: number } | null;
  markets?: {
    "1x2": { home: number; draw: number; away: number };
    xg: { home: number; away: number; total: number };
    total: { over15: number; over25: number; over35: number };
    h1: Half;
    h2: Half;
    btts: { yes: number };
  };
  heatmap?: number[][];
  top_scores?: ScoreProb[];
};

export type Bucket = { lo: number; hi: number; n: number; predicted: number; observed: number };

export type TrackRecord = {
  market: string;
  label: string;
  league: LeagueMeta | null;
  model: Summary;
  model_on_market_subset?: Summary;
  bookmaker?: Summary;
  roi?: { bets: number; profit_units: number; roi: number | null; rule: string };
  calibration: Record<string, Bucket[]>;
  rolling_log_loss: { date: string; model: number | null; market?: number | null }[];
  counts: Record<string, number>;
  recent: {
    id: string;
    league: LeagueMeta;
    kickoff: string;
    source: "live" | "backtest";
    home: Team;
    away: Team;
    score: Score;
    model: number | number[];
    market: number | number[] | null;
    outcome: number;
  }[];
  markets_available: Record<string, string>;
};

export type ModelCard = {
  model_version: string;
  trained_at: string;
  train_seasons: string;
  params: {
    xi: number;
    l2: number;
    promoted_shift: number;
    window_days: number;
    sot_weight?: number; // share of each "goal" count taken from shots on target
    calibration?: { scale: number; bias: number[]; weight: number[]; n: number }; // Elo layer; n = 0 means off
  };
  metrics: {
    markets: Record<string, { label: string; model: Summary; bookmaker?: Summary; roi?: TrackRecord["roi"] }>;
    leagues: Record<string, LeagueBacktest>;
    per_season_1x2: { season: string; n: number; model_log_loss: number; bookmaker_log_loss: number | null }[];
    ft_direct_1x2_log_loss: number;
  };
};

export type Health = {
  status: "ok" | "degraded";
  jobs: Record<string, { status: string; started_at: string; finished_at: string | null; message: string }>;
  latest_result: string | null;
  model_version: string | null;
  scheduler: { enabled: boolean; running_job: string | null; refresh_every_hours: number; retrain_every_days: number };
};

export type AccaGroup = "result" | "double" | "goals" | "btts";

export type AccaLeg = {
  match_id: string;
  key: string;
  group: AccaGroup;
  label: string;
  p: number; // Scorivo chance: the model, averaged with the bookmaker where it has priced the market
  model_p: number;
  odds: number;
  priced: boolean;
  market_p: number | null;
  match: MatchCard;
  won: boolean | null;
};

export type AccaBacktest = {
  accas: number;
  won: number;
  hit_rate: number;
  expected_hit_rate: number;
  market_hit_rate: number | null;
  median_odds: number;
  mean_legs: number;
  profit_units: number;
  roi: number;
  longest_losing_run: number;
  first: string;
  last: string;
  cumulative: { date: string; profit: number }[];
  recent: { date: string; legs: number; odds: number; chance: number; market_p: number | null; won: boolean }[];
  scope: { groups: AccaGroup[]; from: string; league: string | null };
};

export type AccaSettings = {
  mode: "target" | "likely";
  target: number;
  legs: number;
  min_p: number;
  markets: AccaGroup[];
  priced_only: boolean;
  league: string | null;
};

export type AccaView = {
  date: string;
  today: string;
  days: number;
  review: boolean;
  strip: { date: string; count: number }[];
  settings: AccaSettings;
  pool: { matches: number; legs: number };
  acca: {
    legs: AccaLeg[];
    total_odds: number;
    chance: number;
    model_p: number;
    market_p: number | null;
    priced_legs: number;
    expected_return: number;
    status: "pending" | "won" | "lost";
    walk_forward: boolean;
  } | null;
  reason: "no_matches" | "no_legs" | "target_unreachable" | "too_few_legs" | null;
  est_margin: number;
  backtest: AccaBacktest | null;
};

export type AccaQuery = Partial<{
  date: string; days: number; mode: string; target: number; legs: number; min_p: number; markets: string;
  priced_only: boolean; league: string; backtest: boolean;
}>;

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function get<T>(path: string, revalidate = 120): Promise<T> {
  await connection(); // render per request (cached briefly below), never at build time
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, { next: { revalidate } });
  } catch {
    throw new ApiError(503, "The prediction service is not reachable. Start it with: uvicorn api.main:app");
  }
  if (res.status === 422) throw new ApiError(404, "Not found"); // a malformed date, league or gameweek in the URL
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const detail = typeof body?.detail === "string" ? body.detail : null;
    // Our API's 404s carry JSON. A bare one comes from the host (no API at that address): unreachable, not "no such match".
    if (res.status === 404 && !detail) throw new ApiError(503, "The prediction service is not reachable at API_URL.");
    throw new ApiError(res.status, detail ?? `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

const qs = (params: Record<string, string | number | boolean | undefined | null>) => {
  const s = new URLSearchParams(
    Object.entries(params).filter(([, v]) => v != null && v !== "").map(([k, v]) => [k, String(v)]),
  ).toString();
  return s ? `?${s}` : "";
};

export const api = {
  // Live scores: the day view and match pages are at most 15 s behind the API, which checks ESPN every minute.
  day: (date?: string, league?: string) => get<DayView>(`/matches${qs({ date, league })}`, 15),
  leagues: () => get<LeagueSummary[]>("/leagues"),
  league: (code: string, gameweek?: number) => get<LeagueDetail>(`/leagues/${encodeURIComponent(code)}${qs({ gameweek })}`),
  match: (id: string) => get<MatchDetail>(`/matches/${encodeURIComponent(id)}`, 15),
  trackRecord: (market: string, league?: string) => get<TrackRecord>(`/track-record${qs({ market, league, limit: 30 })}`),
  acca: (q: AccaQuery) => get<AccaView>(`/acca${qs(q)}`),
  model: () => get<ModelCard>("/model"),
  health: () => get<Health>("/health"),
};
