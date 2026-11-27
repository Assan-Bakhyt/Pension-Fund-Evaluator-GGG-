// JSON API of app.py. The frontend never computes a financial number: it only renders these.

export type Interval = {
  point: number; lo: number; hi: number; level: number; p_value: number; p_holm?: number;
  zero_inside: boolean; distinguishable?: boolean; months: number; block: number; draws: number;
} | null;

export type I18nText = { ru?: string; kk?: string } | null;
export type Coverage = { first: string; last: string; months: number } | null;
export type Entity = {
  id: string; data_key: string; display_name: string; kind: "benchmark" | "ipm";
  colour: string; colour_dark: string; line_width: number | null; portfolio_type: string | null; custodian: string | null; logo: string | null;
  transfer_status: "always_available" | "open" | "closed_to_new_transfers";
  status_since: string | null; status_note: string | null; status_note_i18n: I18nText; status_severity: string | null;
  source: string | null; as_of: string | null; verified: boolean; notes: string | null;
  coverage: Coverage; default_selected: boolean;
};
export type LegalFact = { id: string; statement: string; statement_i18n?: I18nText; effective_from: string | null;
  source: string; source_url: string | null; source_file: string | null; as_of: string; applied: boolean; verified: boolean };
export type Status = "available" | "unavailable_age" | "depends_on_sex" | "age_unknown" | "closed_to_new_transfers"
  | "unknown_restriction" | "no_data";
export type Eligibility = {
  on_date: string; age: number | null; sex: string;
  statuses: Record<string, { status: Status; reason: string; params: Record<string, number | string>;
    source: string | null; as_of: string | null; verified: boolean; allocatable: boolean }>;
  summary: { managers: number; available: number; unavailable_age: number; closed: number; depends_on_sex: number;
    age_unknown: number; unknown_restriction: number; no_data: number };
};
export type Window = { start: string; end: string; months?: number; limited_by?: string | null; unrestricted_start?: string };

export type Meta = {
  managers: { key: string; label: string }[];
  benchmark: { key: string; label: string };
  entities: Entity[];
  registry: { as_of: string; source: string; scenario_colour: string; scenario_colour_dark: string; scenario_line_width: number };
  transfer_rule: LegalFact;
  forecast_limits: { min_age: number; max_retire_age: number };
  windows: string[]; default_window: string; window_dates: Record<string, { start: string; end: string }>;
  as_of: string; pull_dates: string[];
  trials: number; rule_defined: boolean; snapshot: string; offline: boolean; confidence: number;
  sources: { key: string; label: string; source: string; file: string; pull_date: string;
             first_month?: string; last_month?: string; first_date?: string; last_date?: string; rows: number }[];
  join: Record<string, unknown>;
};

export type Point = { month: string; value: number };

export type Overview = {
  as_of: string; window: Window; mode: "nominal" | "real"; amount: number;
  coverage: Record<string, Coverage>;
  series: Record<string, { partial: boolean; first: string; path: Point[] }>;
  annual: Record<string, { year: number; return: number; months: number }[]>;
  kpi: {
    window: { start: string; end: string; months: number };
    cagr: number; cagr_benchmark: number; final: number; final_benchmark: number;
    gain: number; gain_vs_benchmark: number; mdd: number; mdd_benchmark: number; m2: Interval;
    m2_real: number; prices_final: number;
  } | null;
  m2_all: Record<string, Interval>;
  prices: Point[];
  specialists: Record<string, Spec | null>;
  honesty: { dropped_in_window: string[]; after_end_waiting_for_macro: string[] };
};

export type Spec = { months: number; first: string; cagr: number; vol: number; sharpe: number; sharpe_se: number;
  sortino: number; mdd: number; hit_rate: number; autocorr: number; beta?: number; beta_lo?: number; beta_hi?: number;
  r2?: number; corr?: number; te?: number; ir?: number | null };

export type Split = { share: number; amount: number; window: { start: string; end: string; months: number };
  all_enpf_kzt: number; all_manager_kzt: number; one_off_kzt: number; rebalanced_kzt: number; vol_mix: number;
  vol_average: number; benefit: number; worst_fall_mix: number; vol_manager: number; vol_benchmark: number; correlation: number };

export type Fall = { depth: number; peak_month: string | null; bottom_month: string; peak_value: number;
  bottom_value: number; loss_kzt: number; recovery_months: number | null };
export type RiskFund = { fall: Fall; vol: number; risk_level: string; var: number; var_kzt: number; cvar: number;
  worst_month: number; worst_month_at: string; real_cagr: number; cagr: number; sharpe: number;
  rolling_return: Point[]; rolling_vol: Point[] };
export type Risk = { as_of: string; window: { start: string; end: string; months: number }; amount: number;
  funds: Record<string, RiskFund>; var_level: number; risk_bands: { upper: number | null; label: string }[];
  m2: { alpha: number; sigma_benchmark: number; manager_return_at_benchmark_risk: number;
        benchmark_return: number; alpha_kzt_per_year: number } };

export type CompFund = { label: string; missing?: string; as_of?: string; portfolio?: string; total_kzt?: number;
  classes?: { id: string; label: string; share: number }[];
  categories?: { name: string; class: string; share: number }[];
  currency_as_of?: string; currency?: { code: string; share: number }[]; foreign_share?: number;
  totals_match?: boolean; files?: string[]; pull_date?: string; source?: string };
export type Composition = { classes: { id: string; label: string }[]; funds: Record<string, CompFund> };

export type Pct = { p5: number; p25: number; p50: number; p75: number; p95: number };
export type FcRow = Pct & { month: number; age: number };
export type FcOption = { share: number; nominal: FcRow[]; real: FcRow[]; final_nominal: Pct; final_real: Pct;
  contributions_nominal_median: number; contributions_real: number;
  growth_nominal_median: number; growth_real_median: number };
export type Forecast = { months: number; monthly_contribution: number; history_months: number;
  history_from: string; history_to: string; options: { enpf_only: FcOption; with_manager: FcOption };
  paths: number; seed: number; block_months: number; transfer_rule: LegalFact;
  inputs: Record<string, number> };
export type ForecastIn = { manager: string; age: number; retire_age: number; balance: number; salary: number;
  contribution_rate: number; share: number };

export type Mix = {
  hypothetical: true; rebalance: "none" | "annual"; amount: number; as_of: string; window: Window;
  weights: Record<string, number>; weights_pct: Record<string, number>; remainder: number; remainder_pct: number;
  final_kzt: number; final_benchmark_kzt: number; gain_vs_benchmark_kzt: number; cumulative: number;
  cagr: number; cagr_benchmark: number; vol: number; vol_benchmark: number; mdd: number; mdd_benchmark: number;
  worst_fall: { peak_month: string | null; bottom_month: string }; recovery_months: number | null;
  sharpe: number; sharpe_se: number; sharpe_benchmark: number; m2: Interval; m2_magnitude: number;
  real_cagr: number; real_cagr_benchmark: number;
  diversification: { effect: number; meaningful: boolean; weighted_avg_vol: number; vol_mix: number };
  correlation: { keys: string[]; cells: { value: number; strength: number }[][] };
  contributions: { key: string; weight: number; start_kzt: number; end_kzt: number; gain_kzt: number }[];
  component_vol: Record<string, number>;
  path: Point[]; path_real: Point[]; component_paths: Record<string, Point[]>;
  presets: Record<string, Record<string, number>>;
  one_year_rule: LegalFact; several_ipms_rule: LegalFact;
};
export type MixIn = { weights_pct: Record<string, number>; keys: string[]; window: string; amount: number;
  rebalance: "none" | "annual"; age: number | null; sex: string };

/** A request the core refused as impossible for this saver (422): shown as a message, not as an error. */
export class Refused extends Error {
  constructor(message: string, public code: string) { super(message); }
}

export type StratSummary = { vol: number; real_cagr: number; cagr: number; mdd: number; sharpe: number; sharpe_se: number;
  sortino: number; months: number; final_kzt: number; path: Point[]; path_real: Point[] };
export type StratDecision = { decision: string; effective: string; weights: Record<string, number> | null;
  feasible: boolean; executed: boolean; turnover: number };
export type Strategy = {
  today: {
    as_of: string; window: { start: string; end: string; months: number }; feasible: boolean; fallback: boolean;
    funds: string[]; excluded: { key: string; reason: "not_allowed" | "short_history" }[];
    weights: Record<string, number>; weights_pct: Record<string, number>; kzt: Record<string, number>;
    vol: number; vol_benchmark: number; real_return: number; real_return_benchmark: number;
    real_return_by_fund: Record<string, number>; shrinkage: number; amount: number;
  };
  backtest: {
    window: { start: string; end: string; months: number }; test_locked: boolean;
    portfolios: Record<"strategy" | "benchmark" | "equal" | "gmv", StratSummary>;
    objectives: { vol_below_benchmark: boolean; real_cagr_nonnegative: boolean };
    decisions: StratDecision[]; sharpe_diff: Interval;
  };
  params: { version: string; lookback: number; lookback_neighbours: number[]; covariance: string; real_floor: number;
    min_history: number; rebalance_every: number; execution_delay: number };
  windows: Record<string, [string, string]>; costs: number[]; benchmark: string; excluded_by_register: string[];
};

export type EBlock = { title: string; status: "ok" | "awaiting_rule"; [k: string]: unknown };
export type RuleLab = {
  status: "ok" | "rule_not_defined";
  rule_card: Record<string, { title: string; text: string; red: boolean }>;
  result_card: { written: boolean; lines: string[] };
  cost_levels: number[]; test_locked: boolean;
  evidence: Record<string, EBlock>;
};
export type Trials = { columns: string[]; rows: Record<string, string | number | null>[] };

async function get<T>(url: string): Promise<T> {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: ${r.status} ${await r.text()}`);
  return r.json() as Promise<T>;
}

/** Query string without empty values (an omitted parameter keeps the API default). */
function params(q: Record<string, string | null | undefined>) {
  return new URLSearchParams(Object.entries(q).filter(([, v]) => v != null && v !== "") as [string, string][]);
}

export const api = {
  meta: () => get<Meta>("/api/meta"),
  overview: (q: { manager: string | null; keys: string[]; window: string; mode: string; amount: number }) =>
    get<Overview>(`/api/overview?${params({ ...q, keys: q.keys.join(","), amount: String(q.amount) })}`),
  risk: (q: { manager: string; keys: string[]; window: string; amount: number }) =>
    get<Risk>(`/api/risk?${params({ ...q, keys: q.keys.join(","), amount: String(q.amount) })}`),
  split: (q: { manager: string; keys: string[]; window: string; amount: number; share: number }) =>
    get<Split>(`/api/split?${params({ ...q, keys: q.keys.join(","), amount: String(q.amount), share: String(q.share) })}`),
  eligibility: (q: { age: number | null; sex: string }) =>
    get<Eligibility>(`/api/eligibility?${params({ age: q.age == null ? null : String(q.age), sex: q.sex })}`),
  composition: () => get<Composition>("/api/composition"),
  strategy: (q: { age: number | null; sex: string; amount: number }) =>
    get<Strategy>(`/api/strategy?${params({ age: q.age == null ? null : String(q.age), sex: q.sex, amount: String(q.amount) })}`),
  rulelab: () => get<RuleLab>("/api/rulelab"),
  trials: () => get<Trials>("/api/trials"),
  mix: async (body: MixIn): Promise<Mix> => {
    const r = await fetch("/api/mix", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    if (r.status === 422) {
      const d = await r.json().catch(() => ({}));
      const det = d.detail ?? {};
      throw new Refused(typeof det === "string" ? det : (det.message ?? JSON.stringify(det)), det.code ?? "invalid");
    }
    if (!r.ok) throw new Error(await r.text());
    return r.json();
  },
  forecast: async (body: ForecastIn): Promise<Forecast> => {
    const r = await fetch("/api/forecast", { method: "POST", headers: { "Content-Type": "application/json" },
                                             body: JSON.stringify(body) });
    if (!r.ok) throw new Error(await r.text());
    return r.json();
  },
};
