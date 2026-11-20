// JSON API of app.py. The frontend never computes a financial number: it only renders these.

export type Interval = {
  point: number; lo: number; hi: number; level: number; p_value: number; p_holm?: number;
  zero_inside: boolean; distinguishable?: boolean; months: number; block: number; draws: number;
} | null;

export type Meta = {
  managers: { key: string; label: string }[];
  benchmark: { key: string; label: string };
  windows: string[]; default_window: string; window_dates: Record<string, { start: string; end: string }>;
  as_of: string; pull_dates: string[];
  trials: number; rule_defined: boolean; snapshot: string; offline: boolean; confidence: number;
  sources: { key: string; label: string; source: string; file: string; pull_date: string;
             first_month?: string; last_month?: string; first_date?: string; last_date?: string; rows: number }[];
  join: Record<string, unknown>;
};

export type Point = { month: string; value: number };

export type Overview = {
  as_of: string; window: { start: string; end: string }; mode: "nominal" | "real"; amount: number;
  series: Record<string, { partial: boolean; first: string; path: Point[] }>;
  annual: Record<string, { year: number; return: number; months: number }[]>;
  kpi: {
    window: { start: string; end: string; months: number };
    cagr: number; cagr_benchmark: number; final: number; final_benchmark: number;
    gain: number; gain_vs_benchmark: number; mdd: number; mdd_benchmark: number; m2: Interval;
    m2_real: number; prices_final: number;
  };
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
  paths: number; seed: number; block_months: number; transfer_note: string;
  inputs: Record<string, number> };
export type ForecastIn = { manager: string; age: number; retire_age: number; balance: number; salary: number;
  contribution_rate: number; share: number };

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

export const api = {
  meta: () => get<Meta>("/api/meta"),
  overview: (q: { manager: string; window: string; mode: string; amount: number }) =>
    get<Overview>(`/api/overview?${new URLSearchParams({ ...q, amount: String(q.amount) })}`),
  risk: (q: { manager: string; window: string; amount: number }) =>
    get<Risk>(`/api/risk?${new URLSearchParams({ ...q, amount: String(q.amount) })}`),
  split: (q: { manager: string; window: string; amount: number; share: number }) =>
    get<Split>(`/api/split?${new URLSearchParams({ ...q, amount: String(q.amount), share: String(q.share) })}`),
  composition: () => get<Composition>("/api/composition"),
  rulelab: () => get<RuleLab>("/api/rulelab"),
  trials: () => get<Trials>("/api/trials"),
  forecast: async (body: ForecastIn): Promise<Forecast> => {
    const r = await fetch("/api/forecast", { method: "POST", headers: { "Content-Type": "application/json" },
                                             body: JSON.stringify(body) });
    if (!r.ok) throw new Error(await r.text());
    return r.json();
  },
};
