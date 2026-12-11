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
export type RetirementRule = LegalFact & { male: number; female: number; working_days_before: number };
export type OpvRule = LegalFact & { rate: number; income_cap_mzp: number; min_wage: number; min_wage_year: number;
  max_contribution: number };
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
  retirement_rule: RetirementRule; opv_rule: OpvRule; advisor_horizon: number;
  advisor_defaults: { inflation: number; fx_change: number };
  advisor_rule_card: Record<string, { title: string; text: string; red: boolean }>;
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

/** Strategy tab, HTTP 503: a series a required calculation needs is missing (status DATA_MISSING —
 * the calculation did not run; not INFEASIBLE). Mirrors pfe.core.advisor.DataGap. */
export type DataSeries = "returns" | "cpi" | "usd_kzt" | "currency" | "currency_date" | "snapshot";
export class DataMissing extends Error {
  constructor(message: string, public series: DataSeries, public missing: string[]) { super(message); }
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

// Strategy tab (Pension Advisor 2.0): pfe.core.advisor via POST /api/advisor
export type AdvisorObjective = "maximin" | "variance" | "parity" | "return" | "equal";
export type AdvisorIn = {
  age: number; sex: "male" | "female"; amount: number; contribution: number; contribution_growth: number;
  growth_from_month: number; nbrk: number; objective: AdvisorObjective; limit: number | null;
  inflation: number; fx_change: number;
};
// Rule card RULE_CARD_ADVISOR.md: INFEASIBLE = Do Nothing, so every portfolio field is null (no target weights)
export type AdvisorBreach = "real_floor" | "loss_limit" | "no_manager";
export type AdvisorPick = {
  nbrk: number; private: number; objective: AdvisorObjective; limit: number | null; real_floor: boolean;
  candidates: number;   // portfolios tested; 0 = refused before the weight grid (no private manager open)
  status: "FEASIBLE" | "INFEASIBLE"; action: "TRANSFER" | "DO_NOTHING"; breach: AdvisorBreach[];
  weights: number[] | null; private_weights: number[] | null; annual_return: number | null; volatility: number | null;
  real_mean: number | null; real_hist: number | null;
  stresses: Record<string, number> | null; worst: number | null; usd_share: number | null;
};
/** 100% NBK (benchmark, always computed) or the same objective without the real-return floor (R6). */
export type AdvisorComparison = {
  weights: number[] | null; annual_return: number | null; volatility: number | null; real_mean: number | null;
  real_hist: number | null; real_return: number | null; real_floor_ok: boolean | null; worst: number | null;
  loss: number | null; status?: "FEASIBLE" | "INFEASIBLE"; breach?: AdvisorBreach[]; limit_ok?: boolean;
};
export type AdvisorCheck = { total: number; weights_now: number[]; targets: number[]; transfer: number; transfers: number[] };
export type ClientCurrency = {
  complete: boolean; missing: string[]; dates: string[]; as_of: string | null;
  currencies: { code: string; share: number; amount: number; by_fund: Record<string, number> }[];
  fund_shares?: Record<string, Record<string, number>>;
};
export type FxStress = { shock: number; percentile: number; horizon_months: number; start: string; end: string;
  observations: number; worst: number; worst_month: string; source: string; file: string; pull_date: string };
export type Advisor = AdvisorPick & {
  funds: string[]; initial: number[] | null; loss: number | null; real_return: number | null; fx_effect: number | null;
  currency: ClientCurrency | null; fx_stress: FxStress;
  comparisons: { benchmark: AdvisorComparison; no_floor: AdvisorComparison };
  covariance: "ledoit_wolf"; shrinkage: number;
  fx: { change: number; usd_share: number; usd_value: number; effect: number; after: number } | null;
  profile: { retire_age: number; years_to_retirement: number; months_to_retirement: number; horizon_months: number;
    contributions_12m: number; contributions_to_capital: number; contribution_after_growth: number;
    contribution_cap: number | null; growth_capped: boolean;
    example_fall: number; example_after_fall: number;
    limit_examples: { limit: number; loss: number; after: number }[] };
  cards: (AdvisorPick & { loss: number | null })[];
  months: { month: string; balances: number[]; contribution: number; total: number }[];
  year: (AdvisorCheck & { month: string; months: number; contributions: number; income: number }) | null;
  total: number | null; contributions: number | null; investment_income: number | null;
  final_weights: number[] | null; targets: number[] | null; transfer: number | null; transfers: number[] | null;
  excluded: { key: string; status: Status }[];
  history: { start: string; end: string; months: number; latest_return_month: string | null;
             covariance: string; shrinkage: number;
             outside_universe: { key: string; months: number; ready: boolean }[] };
  usd_as_of: string; retirement_rule: RetirementRule;
  opv_rule: OpvRule;
};
/** A FEASIBLE result: target weights, allocation, currency block and projection are all present. */
export type AdvisorFeasible = Advisor & {
  weights: number[]; private_weights: number[]; annual_return: number; volatility: number; real_mean: number;
  real_hist: number; stresses: Record<string, number>; worst: number; usd_share: number; initial: number[];
  loss: number; real_return: number; currency: ClientCurrency; total: number; contributions: number;
  investment_income: number; final_weights: number[]; targets: number[]; transfer: number; transfers: number[];
};
export const isFeasible = (d: Advisor): d is AdvisorFeasible => d.status === "FEASIBLE";

// Personalized Strategy tab: pfe.core.profile via POST /api/advisor with objective "personal" (DECISIONS #58)
export type PersonalIn = {
  objective: "personal"; age: number; sex: "male" | "female" | "unspecified"; amount: number;
  income_mode: "opv" | "salary"; contribution: number; salary: number | null; still_employed: boolean;
  rt_answers: number[] | null; limit: number | null; nbrk_mode: "auto" | "manual"; nbrk: number;
  current_weights: Record<string, number> | null;
};
export type InvestmentDecision = "PAYOUT" | "DATA_MISSING" | "INFEASIBLE" | "KEEP_ENPF" | "TRANSFER_CAUTION" | "TRANSFER";
export type PersonalFilter = "real_floor" | "loss_limit" | "recovery";
export type PersonalBreach = PersonalFilter | "risk_target" | "no_manager" | "private_cap" | "combined";
export type RecoveryRow = { completed: number; current: number; observed: number; months: number; depth: number;
  start: string | null; end: string | null; months_available: number; pass: boolean };
export type FilterRows = {
  real_floor: { applied: boolean; pass: boolean; value: number; annual: number };
  loss_limit: { applied: boolean; pass: boolean; limit: number | null; worst: number; loss: number };
  recovery: RecoveryRow;
};
export type PersonalPortfolio = {
  weights: number[]; annual_return: number; expected_return: number; mu_monthly: number; volatility: number;
  real_mean: number; real_hist: number; real_floor_ok: boolean; stresses: Record<string, number>; worst: number;
  usd_share: number; hhi: number; amounts: number[]; loss: number; filters?: FilterRows;
};
export type Personal = {
  objective: "personal"; funds: string[]; model_version: string;
  contribution_summary: { mode: "opv" | "salary"; employed: boolean; typed: number; raw: number; monthly: number;
    annual: number; cap: number | null; capped: boolean; cap_verified: boolean; real_growth: number };
  risk_profile: { years: number; pv_c: number; hcr: number | null; status: string; rc: number | null; rt: number | null;
    glide: number | null; s: number | null; limited_by: ("rc" | "rt" | "glide")[]; saved_share: number | null };
  glide_nodes: [number, number][]; assumptions: Record<string, number>;
  retirement: { retire_age: number; years: number; months: number; sex_assumed: boolean };
  nbrk_mode: "auto" | "manual"; nbrk: number | null; limit: number | null; private_cap: number;
  months_to_retirement: number; limit_examples: { limit: number; loss: number; after: number }[];
  status: "FEASIBLE" | "INFEASIBLE" | "PAYOUT" | "DATA_MISSING" | null; action: "TRANSFER" | "DO_NOTHING" | null;
  breach: PersonalBreach[]; investment_decision: InvestmentDecision | null; decision_rule: number | null;
  decision_reasons?: string[];
  // present once the calculation ran (not for PAYOUT / DATA_MISSING / unanswered risk questions)
  target_volatility?: { sigma_min: number; sigma_maxret: number; sigma_target: number; min_weights: number[];
    maxret_weights: number[]; base_candidates: number };
  nbrk_check?: PersonalPortfolio & { filters: FilterRows; pass: boolean; within_target: boolean };
  candidates?: number; real_filter_applied?: boolean; months_available?: number;
  filter_counts?: Record<PersonalBreach | "all", number> | null;
  no_filter?: (PersonalPortfolio & { filters: FilterRows }) | null;
  selected?: PersonalPortfolio | null; filter_results?: FilterRows | null;
  weights?: number[] | null; amounts?: number[] | null; delta_mu?: number | null; delta_expected?: number | null;
  rebalance?: { current: number[]; turnover: number; amount: number } | null;
  recovery_results?: { portfolio: RecoveryRow; funds: (RecoveryRow & { key: string })[] } | null;
  schedule?: { next_review: string; next_glide_node: { years: number; in_years: number; c: number } | null };
  excluded?: { key: string; status: Status }[];
  history?: Advisor["history"]; fx_stress?: FxStress; usd_as_of?: string;
  shock_values?: Record<string, number[]>;
  data_version?: { returns_to: string | null; estimates_to: string; usd_as_of: string };
};

export type EBlock ={ title: string; status: "ok" | "awaiting_rule"; [k: string]: unknown };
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
  advisor: async (body: AdvisorIn): Promise<Advisor> => {
    const r = await fetch("/api/advisor", { method: "POST", headers: { "Content-Type": "application/json" },
                                            body: JSON.stringify(body) });
    if (r.status === 422) {
      const d = await r.json().catch(() => ({}));
      const det = d.detail ?? {};
      throw new Refused(typeof det === "string" ? det : (det.message ?? JSON.stringify(det)), det.code ?? "invalid");
    }
    if (r.status === 503) {
      const det = (await r.json().catch(() => ({}))).detail ?? {};
      if (det.status === "DATA_MISSING") throw new DataMissing(det.message ?? "", det.series, det.missing ?? []);
      throw new Error(typeof det === "string" ? det : JSON.stringify(det));
    }
    if (!r.ok) throw new Error(await r.text());
    return r.json();
  },
  personal: async (body: PersonalIn): Promise<Personal> => {
    const r = await fetch("/api/advisor", { method: "POST", headers: { "Content-Type": "application/json" },
                                            body: JSON.stringify(body) });
    if (r.status === 422) {
      const det = (await r.json().catch(() => ({}))).detail ?? {};
      throw new Refused(typeof det === "string" ? det : (det.message ?? JSON.stringify(det)), det.code ?? "invalid");
    }
    if (r.status === 503) {
      const det = (await r.json().catch(() => ({}))).detail ?? {};
      if (det.status === "DATA_MISSING") throw new DataMissing(det.message ?? "", det.series, det.missing ?? []);
      throw new Error(typeof det === "string" ? det : JSON.stringify(det));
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
