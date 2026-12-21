export interface User {
  id: string;
  email: string;
  display_name: string;
  balance_cents: number;
  is_admin: boolean;
  email_verified: boolean;
}

export type Me = User;

export type Market = "h2h" | "spreads" | "totals";

export interface OddsLine {
  id: string;
  market: Market;
  outcome: string;
  /** The player for a prop; empty for game-level markets. */
  participant: string;
  price_american: number;
  point: number | null;
}

export interface Game {
  id: string;
  home_team: string;
  away_team: string;
  commence_time: string;
  odds_lines: OddsLine[];
  /** This league offers player props (they open about two days before kickoff). */
  has_props: boolean;
}

export interface GamesResponse {
  odds_updated_at: string | null;
  games: Game[];
}

export type BetStatus = "pending" | "won" | "lost" | "push" | "void";
export type LegResult = "pending" | "won" | "lost" | "push" | "void";

export interface BetGame {
  id: string;
  sport: string;
  home_team: string;
  away_team: string;
  commence_time: string;
  completed: boolean;
  home_score: number | null;
  away_score: number | null;
}

export interface BetLeg {
  market: Market;
  outcome: string;
  participant: string;
  price_american: number;
  point: number | null;
  result: LegResult;
  game: BetGame;
}

export interface Bet {
  id: string;
  stake_cents: number;
  potential_payout_cents: number;
  payout_cents: number | null;
  status: BetStatus;
  created_at: string;
  settled_at: string | null;
  legs: BetLeg[];
}

export type LedgerKind =
  | "signup_bonus"
  | "bet_stake"
  | "bet_payout"
  | "bet_refund"
  | "admin_adjustment"
  | "daily_topup";

export interface LedgerEntry {
  id: string;
  amount_cents: number;
  balance_after_cents: number;
  kind: LedgerKind;
  bet_id: string | null;
  note: string | null;
  created_at: string;
}

/** GET /api/wallet/topup: whether the daily top-up can be claimed now. */
export interface TopUpStatus {
  available: boolean;
  amount_cents: number;
  target_cents: number;
  open_stake_cents: number;
  next_available_at: string | null;
  reason: string | null;
}

export interface AdminUser {
  id: string;
  email: string;
  display_name: string;
  balance_cents: number;
  is_admin: boolean;
  email_verified: boolean;
  created_at: string;
}

/** A tapped odds button: the line plus the game it belongs to. */
export interface Selection {
  game: Game;
  line: OddsLine;
}

export interface LeaderboardRow {
  rank: number;
  user_id: string;
  display_name: string;
  profit_cents: number;
  staked_cents: number;
  wins: number;
  losses: number;
  pushes: number;
  open_bets: number;
}

export interface StuckGame {
  game_id: string;
  home_team: string;
  away_team: string;
  commence_time: string;
  open_bets: { bet_id: string; user_id: string; display_name: string; stake_cents: number }[];
}

export interface Sport {
  slug: string;
  name: string;
  in_season: boolean;
  upcoming_games: number;
  spread_label: string;
  season_note: string;
}

export interface PropMarket {
  key: string;
  label: string;
  short: string;
  kind: "over_under" | "yes";
}

export interface GameProps {
  game: Game;
  unavailable_reason: string | null;
  markets: PropMarket[];
  lines: OddsLine[];
}

export interface PropToGrade {
  leg_id: string;
  bet_id: string;
  user_id: string;
  display_name: string;
  market: string;
  outcome: string;
  participant: string;
  point: number | null;
  price_american: number;
  home_team: string;
  away_team: string;
  commence_time: string;
  home_score: number | null;
  away_score: number | null;
}

export interface ApiUsage {
  monthly_credits: number;
  used: number;
  remaining: number;
  projected: number;
  resets_on: string; // YYYY-MM-DD
  floor: number;
  status: "ok" | "warning" | "paused";
  last_call_at: string | null;
  by_kind: Record<string, number>;
  by_day: { day: string; credits: number }[];
  last_month_used: number | null;
}
