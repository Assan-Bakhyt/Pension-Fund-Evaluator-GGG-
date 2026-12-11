// Strategy tab (Pension Advisor 2.0): 1 profile -> 2 investment preferences -> 3 portfolio.
// Every number comes from POST /api/advisor (pfe.core.advisor); this file only renders and formats.
import { useId, useState, type ReactNode } from "react";
import { api, DataMissing, isFeasible, Refused, type Advisor as A, type AdvisorBreach, type AdvisorFeasible,
  type AdvisorIn, type AdvisorObjective } from "../api";
import { RuleCard } from "./RuleLab";
import { Advanced, Arrowed, Badge, btn, Card, Disclaimer, ErrorBox, FieldError, Fade, Fold, HelpTip, Loading, NumberField, Range,
  SelectField, Table } from "../components/ui";
import { FundList } from "../components/funds";
import { StatusReason, useEntities } from "../entities";
import { day, kzt, month, num, pct, share, swingLevel, wpct } from "../format";
import { useNames, useT } from "../i18n";
import { useAsync, useChoices, useDebounced, usePersonalRequest } from "../state";
import { useTheme } from "../theme";

const STRESSES = ["private_down", "nbrk_down", "market_crisis", "fx_down"];

export const primary = "inline-flex min-h-11 items-center justify-center rounded-ui bg-navy px-6 text-base font-semibold text-navy-fg shadow-btn hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-45";
export const secondary = "inline-flex min-h-11 items-center justify-center rounded-ui border border-line bg-card px-4 text-sm font-medium text-ink hover:bg-subtle";

export function Tile({ label, value, tone = "ink" }: { label: ReactNode; value: string; tone?: "ink" | "bad" }) {
  return (
    <div className="flex min-w-0 flex-col gap-1 rounded-ui bg-subtle p-4">
      <span className="text-sm text-steel">{label}</span>
      <span className={`num text-[22px] leading-tight font-semibold ${tone === "bad" ? "text-bad" : "text-ink"}`}>{value}</span>
    </div>);
}

/** NBK part and private part of one portfolio, as a two-colour bar. */
function SplitBar({ nbrk, priv }: { nbrk: number; priv: number }) {
  const { meta } = useChoices();
  const { colour, scenario } = useEntities();
  const part = (w: number, bg: string) => w > 0 && (
    <span className="num flex items-center justify-center text-xs font-medium text-white" style={{ width: `${w}%`, background: bg }}>
      {w >= 8 ? share(w) : ""}</span>);
  return (
    <div className="flex h-6 w-full overflow-hidden rounded-ui bg-subtle" role="img" aria-label={`${share(nbrk)} / ${share(priv)}`}>
      {part(nbrk, colour(meta.benchmark.key))}{part(priv, scenario)}
    </div>);
}

/** Share as text; a tiny non-zero share is not shown as 0.00%. */
const ccyPct = (v: number) => (v > 0 && v < 0.00005 ? "< 0.01%" : pct(v, 2));

/** The saver's currency structure: d_c = Σ w_i d_{i,c}, from the same ENPF numbers as the Portfolios page. */
function Currency({ d }: { d: AdvisorFeasible }) {
  const a = useT().adv;
  const names = useNames();
  const { colors } = useTheme();
  const cur = d.currency;
  const fill = (code: string) => (code === "KZT" ? "bg-ink" : code === "USD" ? "" : "bg-fog");
  if (!cur.complete) {
    return (
      <Card className="flex flex-col gap-2">
        <h3 className="text-[17px] font-medium text-ink">{a.ccyTitle}</h3>
        <FieldError>{cur.missing.length ? a.ccyMissing(cur.missing.map((k) => names[k]).join(", "))
          : a.ccyDates(cur.dates.map(day).join(", "))}</FieldError>
      </Card>);
  }
  const held = d.funds.map((k, i) => ({ k, w: d.weights[i] })).filter((x) => x.w > 0);
  const codes = cur.currencies.map((c) => c.code);
  return (
    <Card className="flex flex-col gap-4">
      <div>
        <h3 className="text-[17px] font-medium text-ink">{a.ccyTitle}</h3>
        <p className="mt-1 text-sm text-steel">{a.ccyLead(day(cur.as_of))}</p>
      </div>
      <div className="flex h-7 w-full overflow-hidden rounded-ui bg-subtle" role="img"
        aria-label={cur.currencies.map((c) => `${c.code} ${ccyPct(c.share)}`).join(", ")}>
        {cur.currencies.filter((c) => c.share > 0).map((c) => (
          <span key={c.code} title={`${c.code} · ${ccyPct(c.share)} · ${kzt(c.amount)}`}
            className={`num flex min-w-0 items-center justify-center border-r-2 border-card text-xs font-semibold last:border-r-0
              ${c.code === "KZT" ? "text-card" : c.code === "USD" ? "text-white" : "text-ink"} ${fill(c.code)}`}
            style={{ width: `${c.share * 100}%`, background: c.code === "USD" ? colors.classes[2] : undefined }}>
            {c.share >= 0.07 ? `${c.code} ${pct(c.share, 2)}` : ""}
          </span>))}
      </div>
      <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {cur.currencies.map((c) => (
          <li key={c.code} className="flex items-center justify-between gap-3 rounded-ui bg-subtle px-4 py-3">
            <span className="flex items-center gap-2">
              <span aria-hidden="true" className={`h-3 w-3 rounded-full ${fill(c.code)}`}
                style={{ background: c.code === "USD" ? colors.classes[2] : undefined }} />
              <span className="num text-[15px] font-semibold text-ink">{c.code}</span>
              <span className="num text-sm text-steel">{ccyPct(c.share)}</span>
            </span>
            <span className="num text-[15px] font-semibold text-ink">{kzt(c.amount)}</span>
          </li>))}
      </ul>
      {cur.fund_shares && (
        <Fold summary={a.ccyHow}>
          <Table head={[a.ccyFund, a.ccyWeight, ...codes]} align={["l", ...codes.map(() => "r" as const), "r"]}
            rows={[
              ...held.map(({ k, w }) => [names[k], pct(w, 2), ...codes.map((c) => ccyPct(cur.fund_shares![k][c] ?? 0))]),
              [<b key="t" className="font-semibold text-ink">{a.ccyTotal}</b>, pct(1, 0),
                ...cur.currencies.map((c) => <b key={c.code} className="font-semibold text-ink">{ccyPct(c.share)}</b>)],
            ]} />
        </Fold>)}
    </Card>);
}

/** Direct effect of a USD/KZT move on the capital (the slider re-prices the same currency structure). */
function FxEffect({ d, change, onChange }: { d: AdvisorFeasible; change: number; onChange: (v: number) => void }) {
  const a = useT().adv;
  const fx = d.fx;
  return (
    <Card className="flex flex-col gap-4">
      <h3 className="text-[17px] font-medium text-ink">{a.fxTitle}</h3>
      {!fx ? <p className="text-sm text-steel">{a.fxNoData}</p> : <>
        <div className="flex flex-col gap-2">
          <div className="flex items-center justify-between gap-3">
            <label htmlFor="adv-fx" className="text-sm font-medium text-ink">{a.fxSlider}</label>
            <span className="num text-sm font-semibold text-ink">{change > 0 ? "+" : change < 0 ? "−" : ""}{Math.abs(change)}%</span>
          </div>
          <Range id="adv-fx" value={change} min={-50} max={50} step={1} label={a.fxSlider} onChange={onChange} />
          <div className="num flex justify-between text-xs text-steel"><span>−50%</span><span>0%</span><span>+50%</span></div>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <Tile label={<>{a.fxUsd} · <span className="num">{pct(fx.usd_share, 2)}</span></>} value={kzt(fx.usd_value)} />
          <Tile label={a.fxEffect} value={kzt(fx.effect)} tone={fx.effect < 0 ? "bad" : "ink"} />
          <Tile label={a.fxAfter} value={kzt(fx.after)} />
        </div>
        <p className="text-xs text-steel">{a.fxNote}</p>
      </>}
    </Card>);
}

/** Status "not enough data" (DATA_MISSING, HTTP 503): the calculation did not run — distinct from Infeasible / Do Nothing. */
export function DataMissingBox({ e }: { e: DataMissing }) {
  const a = useT().adv;
  const names = useNames();
  const list = e.missing.map((m) => e.series === "currency" ? (names[m] ?? m)
    : e.series === "currency_date" ? day(m) : month(m)).join(", ");
  return (
    <div role="alert" className="flex flex-col gap-2 rounded-ui border border-l-4 border-line border-l-warn bg-card p-5">
      <div><Badge tone="warn">{a.dataTitle}</Badge></div>
      <p className="text-[15px] text-ink">{(a.dataWhy[e.series] ?? a.dataWhy.snapshot)(list)}</p>
      <p className="text-sm text-steel">{a.dataTail}</p>
      {e.series === "snapshot" && e.message && <p className="font-mono text-xs text-steel">{e.message}</p>}
    </div>);
}

/** The actual 24-month window of the calculation, and why it ends before the latest fund returns (CPI lag). */
export function WindowNote({ d }: { d: Pick<A, "history"> }) {
  const a = useT().adv;
  const h = d.history;
  const names = useNames();
  const lag = h.latest_return_month != null && h.latest_return_month > h.end;
  const out = h.outside_universe ?? [];
  return (
    <p className="text-sm text-steel">
      {a.windowLine(month(h.start), month(h.end), h.months)}
      {lag && <> {a.windowCpiLag(month(h.latest_return_month!), month(h.end))}</>}
      {" "}{a.windowLive}
      {out.length > 0 && <> {a.outside(out.map((x) => a.outsideItem(names[x.key] ?? x.key, x.months, x.ready)).join("; "))}</>}
    </p>);
}

/** Expected inflation (rule card R7 scenario input): only the real return shown, not the portfolio choice. */
function InflationField({ value, onChange }: { value: number; onChange: (v: number) => void }) {
  const a = useT().adv;
  return (
    <Card className="flex flex-col gap-3">
      <div>
        <h3 className="text-[17px] font-medium text-ink">{a.settings}</h3>
        <p className="mt-1 text-sm text-steel">{a.settingsLead}</p>
      </div>
      <div className="sm:max-w-xs">
        <NumberField label={a.inflation} suffix="%" value={value}
          onChange={(v) => Number.isFinite(v) && v > -100 && v <= 1000 && onChange(v)} />
      </div>
    </Card>);
}

/** Managers left out because the saver's age is over their limit, with the register's reason. */
function Excluded({ d }: { d: A }) {
  const a = useT().adv;
  const names = useNames();
  if (!d.excluded.length) return null;
  return (
    <div className="flex flex-col gap-1 rounded-ui bg-subtle px-4 py-3">
      <p className="text-sm font-medium text-ink">{a.excluded(d.excluded.map((x) => names[x.key]).join(", "))}</p>
      {d.excluded.map((x) => <StatusReason key={x.key} k={x.key} />)}
    </div>);
}

/** Investment objective: every strategy as a card with a short explanation; exactly one is chosen (radio
 * group), the others are greyed out. */
/** Line icons of the strategies (24×24, stroke = currentColor). */
const GOAL_ICONS: Record<AdvisorObjective, ReactNode> = {
  // shield with a check: protection against the worst stress
  maximin: <><path d="M12 3l7 3v5.5c0 4.4-3 8.2-7 9.5-4-1.3-7-5.1-7-9.5V6l7-3z" /><path d="M8.8 12.2l2.2 2.2 4.2-4.4" /></>,
  // a wild wave calmed into a flat line: low volatility
  variance: <><path d="M3 9c1.5-3 3-3 4.5 0s3 3 4.5 0" /><path d="M14 9h7" /><path d="M3 16h18" /></>,
  // scales: risk balanced between managers
  parity: <><path d="M12 4v16M8 20h8M5 7h14" /><path d="M5 7l-2.5 6a3 3 0 005 0L5 7zM19 7l-2.5 6a3 3 0 005 0L19 7z" /></>,
  // rising chart: maximum return
  return: <><path d="M3 17l6-6 4 4 8-8" /><path d="M15 7h6v6" /></>,
  // pie cut into equal parts: equal split
  equal: <><circle cx="12" cy="12" r="8.5" /><path d="M12 3.5V12l7.4 4.2M12 12l-7.4 4.2" /></>,
};

/** One choice of a card radio group: check mark top right, a picture, a title and a short text.
 * The chosen card is outlined; the others are greyed out. */
export function OptionCard({ name, on, onPick, visual, title, children }:
  { name: string; on: boolean; onPick: () => void; visual: (on: boolean) => ReactNode; title: string; children: ReactNode }) {
  return (
    <label className={`relative flex cursor-pointer flex-col gap-3 rounded-ui border p-5 transition
      focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-seafoam
      ${on ? "border-ink bg-card shadow-sm ring-1 ring-ink" : "border-line bg-subtle hover:border-steel hover:bg-card"}`}>
      <input type="radio" name={name} checked={on} onChange={onPick} className="sr-only" />
      <span aria-hidden="true" className={`absolute top-4 right-4 flex h-6 w-6 items-center justify-center rounded-full border-2
        ${on ? "border-navy bg-navy text-navy-fg" : "border-line bg-card"}`}>
        {on && <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3.5">
          <path d="M5 12.5l4.5 4.5L19 7.5" strokeLinecap="round" strokeLinejoin="round" /></svg>}
      </span>
      {visual(on)}
      <span className={`pr-6 text-lg leading-snug font-semibold ${on ? "text-ink" : "text-ink-2"}`}>{title}</span>
      <span className={`text-[15px] leading-relaxed ${on ? "text-ink-2" : "text-steel"}`}>{children}</span>
    </label>);
}

/** A 48×48 tile with a line icon (navy when chosen). */
export function IconTile({ on, children }: { on: boolean; children: ReactNode }) {
  return (
    <span aria-hidden="true" className={`flex h-12 w-12 items-center justify-center rounded-ui transition-colors
      ${on ? "bg-navy text-navy-fg" : "border border-line bg-card text-steel"}`}>
      <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
        strokeLinecap="round" strokeLinejoin="round">{children}</svg>
    </span>);
}

/** Icons of the four bad situations, in the order of STRESSES. */
const SITUATION_ICONS: ReactNode[] = [
  // private managers fall: falling chart
  <><path d="M3 7l6 6 4-4 8 8" /><path d="M15 17h6v-6" /></>,
  // NBK portfolio falls: bank building with a down arrow
  <><path d="M4 10l8-5 8 5M6 10v7M10 10v7M14 10v7M18 10v7M4 20h16" /></>,
  // crisis on every market: lightning
  <><path d="M13 3L5 13.5h6L10 21l8-10.5h-6L13 3z" /></>,
  // tenge strengthens: two arrows exchanging currencies
  <><path d="M4 8h13l-3-3M20 16H7l3 3" /></>,
];

/** Display order and technical names of the five strategies (docs/Advisor.dc.html). */
const ORDER: AdvisorObjective[] = ["variance", "return", "parity", "maximin", "equal"];
const TECH: Record<AdvisorObjective, string> = { variance: "Minimum Variance", return: "Maximum Return", parity: "Risk Parity",
  maximin: "Maximin", equal: "Equal Weight" };

function GoalPicker({ value, onChange }: { value: AdvisorObjective; onChange: (v: AdvisorObjective) => void }) {
  const t = useT();
  const d = t.ds;
  return (
    <div className="flex flex-col gap-3">
      <div role="radiogroup" aria-label={t.adv.objective} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {ORDER.map((o) => {
          const on = value === o;
          return (
            <button key={o} type="button" role="radio" aria-checked={on} onClick={() => onChange(o)}
              className={`lift-sm flex flex-col items-start gap-2 rounded-[18px] border-[1.5px] p-4 text-left
                ${on ? "border-navy bg-navy text-navy-fg dark:border-lime dark:bg-hero dark:text-hero-fg" : "border-line bg-card text-ink hover:border-steel"}`}>
              <span aria-hidden="true" className={`grid h-10 w-10 place-items-center rounded-[12px] ${on ? "pop bg-lime text-lime-ink" : "bg-subtle text-ink-2"}`}>
                <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">{GOAL_ICONS[o]}</svg>
              </span>
              <span className="flex flex-wrap items-center gap-1.5 text-[16px] leading-snug font-bold">{d.strategies[o].name}
                {o === "variance" && <span className="rounded-full bg-lime-soft px-2 py-0.5 text-[11px] font-semibold text-lime-soft-ink">{d.defaultTag}</span>}</span>
              <span className={`text-[14px] leading-[1.45] ${on ? "text-hero-muted" : "text-ink-2"}`}>{d.strategies[o].desc}</span>
              <span className={`text-[12px] ${on ? "text-hero-muted" : "text-steel"}`}>{TECH[o]}</span>
            </button>);
        })}
      </div>
      <p className="text-[14px] leading-relaxed text-ink-2">{t.adv.goalHelp[value]}</p>
    </div>);
}

/** Acceptable temporary drop: one card per limit with what it means in tenge for this saver (amounts from the
 * core: profile.limit_examples) and a bar of what remains, plus "don't know" (no limit). */
export function LossPicker({ value, onChange, examples, amount }: { value: number | null; onChange: (v: number | null) => void;
  examples: A["profile"]["limit_examples"]; amount: number }) {
  const a = useT().adv;
  const name = useId();
  return (
    <fieldset className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-5">
      <legend className="sr-only">{a.lossLabel}</legend>
      {examples.map((e) => (
        <OptionCard key={e.limit} name={name} on={value === e.limit} onPick={() => onChange(e.limit)}
          title={a.lossTitles[e.limit]}
          visual={(on) => (
            <span className="flex flex-col gap-1.5">
              <span className={`num w-fit rounded-ui px-2 py-0.5 text-sm font-semibold
                ${on ? "bg-navy text-navy-fg" : "border border-line bg-card text-ink-2"}`}>{a.lossTag(e.limit)}</span>
              <span className="flex h-3 w-full overflow-hidden rounded-full bg-card" role="img"
                aria-label={a.lossBar(kzt(e.after), kzt(e.loss))}>
                <span className="bg-seafoam-600" style={{ width: `${100 - e.limit}%` }} />
                <span className="bg-bad" style={{ width: `${e.limit}%` }} />
              </span>
              <span className="num flex justify-between text-xs text-steel">
                <span>{a.lossKeep} {kzt(e.after)}</span>
                {e.limit > 0 && <span className="text-bad">{a.lossDrop} −{kzt(e.loss)}</span>}
              </span>
            </span>)}>
          {e.limit === 0 ? a.lossZero(kzt(amount)) : a.lossCard(kzt(e.after), kzt(e.loss))}
        </OptionCard>))}
      <OptionCard name={name} on={value == null} onPick={() => onChange(null)} title={a.lossUnknown}
        visual={(on) => <IconTile on={on}><circle cx="12" cy="12" r="8.5" />
          <path d="M9.6 9.4a2.5 2.5 0 014.8.9c0 1.7-2.4 2.2-2.4 3.7M12 16.8v.2" /></IconTile>}>
        {a.lossUnknownText}
      </OptionCard>
    </fieldset>);
}

function ShareCard({ c, on, onPick, limit }: { c: A["cards"][number]; on: boolean; onPick: () => void; limit: number | null }) {
  const a = useT().adv;
  const why = useBreach();
  return (
    <article className={`flex flex-col gap-3 rounded-ui border bg-card p-4 transition-colors ${on ? "border-ink ring-1 ring-ink" : "border-line"}`}>
      <div className="flex items-center justify-between gap-3">
        <h4 className="num text-[15px] font-semibold text-ink">{a.cardTitle(share(c.nbrk), share(c.private))}</h4>
        <button type="button" aria-pressed={on} onClick={onPick}
          className={`min-h-9 rounded-ui border px-3 text-sm font-medium ${on ? "border-ink bg-subtle text-ink" : "border-line bg-card text-ink-2 hover:bg-subtle"}`}>
          {on ? a.chosen : a.choose}</button>
      </div>
      <SplitBar nbrk={c.nbrk} priv={c.private} />
      {c.status === "INFEASIBLE" ? (
        <div className="flex flex-col gap-1 rounded-ui bg-subtle px-4 py-3">
          <p className="text-[15px] font-semibold text-ink">{a.cardInfeasible}</p>
          <p className="text-sm text-steel">{why(c.breach)}</p>
        </div>
      ) : <>
        <div className="grid grid-cols-2 gap-2 lg:grid-cols-4">
          <Tile label={a.estReturn} value={pct(c.annual_return!, 2)} />
          <Tile label={a.swing} value={pct(c.volatility!, 2)} />
          <Tile label={a.worstStress} value={pct(c.worst!, 2)} tone="bad" />
          <Tile label={a.lossAt} value={kzt(c.loss!)} tone="bad" />
        </div>
        <p className="text-xs text-steel">{a.realLine(pct(c.real_hist!, 2))}</p>
      </>}
      {a.cardText[c.nbrk] && <p className="text-sm text-ink-2">{a.cardText[c.nbrk]}</p>}
      {c.status === "FEASIBLE" && <p className="text-xs text-steel">{a.usdLine(pct(c.usd_share!, 2))}{" "}
        {limit == null ? a.limitNone : a.limitOk}</p>}
    </article>);
}

/** Why a result is Infeasible (rule card R4: identify the breach). */
function useBreach() {
  const a = useT().adv;
  return (b: AdvisorBreach[]) => (b.length === 1 ? a.breach[b[0]] : `${a.breach.real_floor}; ${a.breach.loss_limit} — ${a.breachBoth}`);
}

/** Rule card R6: the chosen result, 100% NBK and the same objective without the real-return floor, side by side. */
function Comparisons({ d }: { d: A }) {
  const a = useT().adv;
  const { benchmark: b, no_floor: nf } = d.comparisons;
  const v = (x: number | null, signed = false) => (x == null ? "—" : pct(x, 2, signed));
  const status = (feasible: boolean, floorOk: boolean | null) => (!feasible ? a.stDoNothing
    : floorOk === false ? <span className="text-bad">{a.floorBad}</span> : a.stOk);
  const row = (name: string, feasible: boolean, floorOk: boolean | null, nbrk: number,
    x: { annual_return: number | null; real_hist: number | null; real_return: number | null; volatility: number | null; worst: number | null }) =>
    [name, status(feasible, floorOk), share(nbrk), v(x.annual_return), v(x.real_hist, true), v(x.real_return, true),
      v(x.volatility), v(x.worst)];
  return (
    <Card className="flex flex-col gap-3">
      <div>
        <h3 className="text-[17px] font-medium text-ink">{a.cmpTitle}</h3>
        <p className="mt-1 text-sm text-steel">{a.cmpLead}</p>
      </div>
      <Table head={a.cmpHead} align={["l", "l", "r", "r", "r", "r", "r", "r"]} rows={[
        row(a.cmpChosen, d.status === "FEASIBLE", d.status === "FEASIBLE" ? true : null, d.nbrk, d),
        row(a.cmpBench, true, b.real_floor_ok, 100, b),
        row(a.cmpNoFloor, nf.status === "FEASIBLE", nf.real_floor_ok, d.nbrk, nf),
      ]} />
    </Card>);
}

/** The personal recommendation next to the experiments (DESIGN_SPEC §4, brief 2.4): the same request as
 * "My strategy" (shared answers), so it does not change while the saver tries other variants here. */
function Recommendation() {
  const t = useT();
  const d = t.ds;
  const names = useNames();
  const body = usePersonalRequest();
  const key = useDebounced(JSON.stringify(body), 300);
  const q = useAsync(() => (key === "null" || !body?.rt_answers ? Promise.resolve(undefined) : api.personal(JSON.parse(key))), [key]);
  const r = body?.rt_answers ? q.data : undefined;
  const dec = r?.investment_decision;
  const x = dec === "KEEP_ENPF" ? r?.nbrk_check : r?.selected;
  const held = r?.weights ? r.weights.map((w, i) => ({ k: r.funds[i], w })).filter((h) => h.w > 0) : [];
  const level = swingLevel(x?.volatility);
  return (
    <aside className="flex flex-col gap-3 rounded-[var(--radius-card)] bg-hero p-6 text-hero-fg sm:p-7">
      <span className="text-[13px] font-semibold tracking-[0.06em] text-lime uppercase">{d.recTitle}</span>
      {!dec || dec === "PAYOUT" || dec === "DATA_MISSING" ? <>
        <p className="text-[16px] leading-relaxed text-hero-muted">{d.recNone}</p>
        <div><a href="#/strategy" className={btn.cta}>{d.recStart}</a></div>
      </> : <>
        <b className="text-[20px] leading-snug">{dec === "INFEASIBLE" ? d.headlineNone
          : held.map((h) => `${names[h.k] ?? h.k} ${wpct(h.w)}`).join(" · ")}</b>
        <span className="text-[13px] font-semibold text-lime">{d.status[dec]}</span>
        {x && <>
          <span className="text-[15px]">{d.avgYear}: <b className="num">{pct(x.expected_return, 1)}</b></span>
          <span className="text-[15px]">{d.swing}: <b>{level ? d.swingLevels[level] : "—"} ({pct(x.volatility, 1)})</b></span>
        </>}
        <span className="text-[13px] leading-relaxed text-hero-muted">{d.recNote}</span>
        <div><a href="#/strategy" className={btn.cta}>{d.recOpen}</a></div>
      </>}
    </aside>);
}

export default function Advisor() {
  const { meta, choices, set } = useChoices();
  const t = useT();
  const a = t.adv;
  const ds = t.ds;
  const names = useNames();
  const why = useBreach();
  const rule = meta.retirement_rule;
  const horizon = meta.advisor_horizon;

  // ---------------------------------------------------------------- profile (shared with "My strategy")
  const sex = choices.sex === "male" || choices.sex === "female" ? choices.sex : null;
  const [rawAge, setRawAge] = useState(choices.age == null ? "" : String(choices.age));
  const n = Number(rawAge);
  const ageInt = rawAge !== "" && Number.isInteger(n) ? n : null;
  const retireAge = sex ? rule[sex] : null;
  const tooOld = ageInt != null && retireAge != null && ageInt >= retireAge;
  const maxAge = retireAge != null ? retireAge - 1 : 100;
  const ageBad = rawAge !== "" && !tooOld && (ageInt == null || ageInt < 18 || ageInt > maxAge);
  const [profile, setProfile] = useState({ contribution_growth: 10, growth_from_month: 13 });
  const contribution = choices.opv;     // shared with the Personalized Strategy tab
  const fromBad = !Number.isInteger(profile.growth_from_month) || profile.growth_from_month < 1 || profile.growth_from_month > horizon;
  const opvMax = meta.opv_rule.max_contribution;   // legal maximum, computed by the core (pfe.core.advisor.opv_cap)
  const opvBad = contribution > opvMax;

  // ---------------------------------------------------------------- strategy settings
  // Scenario sliders start at the rule card's demo values (R7: inflation 10%, USD/KZT −10%; config/advisor_demo.json)
  const [s, setS] = useState({ nbrk: 25, objective: "variance" as AdvisorObjective, limit: null as number | null,
                                inflation: meta.advisor_defaults.inflation, fx_change: meta.advisor_defaults.fx_change });
  const ready = choices.age != null && sex != null && !tooOld && !ageBad && choices.amount > 0 && !fromBad && !opvBad;
  const body: AdvisorIn | null = ready ? { age: choices.age!, sex: sex!, amount: choices.amount, contribution, ...profile, ...s } : null;
  const key = useDebounced(JSON.stringify(body), 300);
  const q = useAsync(() => (key === "null" ? Promise.resolve(undefined) : api.advisor(JSON.parse(key))), [key]);
  const d = ready ? q.data : undefined;
  const [editing, setEditing] = useState(false);
  const showForm = editing || !ready;

  const p = d?.profile;
  const missing = q.error instanceof DataMissing ? q.error : null;
  const err = missing ? <DataMissingBox e={missing} />
    : q.error && !(q.error instanceof Refused) ? <ErrorBox error={q.error} />
    : q.error instanceof Refused ? <FieldError>{q.error.message}</FieldError> : null;
  const level = d && isFeasible(d) ? swingLevel(d.volatility) : null;
  const presets = d ? d.cards.map((c) => c.nbrk).sort((x, y) => x - y) : [0, 25, 50, 75, 100];

  return (
    <section className="flex flex-col gap-7" aria-label={ds.selfTitle}>
      <div className="flex flex-col gap-3">
        <a href="#/strategy" className="group w-fit text-[14px] font-semibold text-ink no-underline"><Arrowed>{ds.selfBack}</Arrowed></a>
        <h1 className="display text-[36px] leading-[1.05] sm:text-[50px]">{ds.selfTitle}</h1>
        <p className="max-w-[680px] text-[18px] leading-[1.55] text-ink-2">{ds.selfLead}</p>
      </div>

      {/* ------------------------------------------------------------ profile line / form */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-[20px] border border-line bg-card px-5 py-3.5">
        <span className="text-[14px] text-ink-2"><b className="text-ink">{ds.profileLabel}</b>{" "}
          {ready ? ds.profileLine(a.years(choices.age!), kzt(choices.amount), kzt(contribution)) : ds.needProfile}</span>
        {ready && <button type="button" className={`${btn.outline} min-h-10 px-4 text-[14px]`} aria-expanded={showForm}
          onClick={() => setEditing(!editing)}>{editing ? ds.doneProfile : ds.editProfile}</button>}
      </div>
      {showForm && (
        <Card className="flex flex-col gap-5">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="flex flex-col gap-1.5">
              <label htmlFor="adv-age" className="text-sm font-medium text-steel">{a.age}</label>
              <input id="adv-age" type="number" inputMode="numeric" min={18} max={maxAge} value={rawAge}
                aria-invalid={ageBad || tooOld} placeholder={`18–${maxAge}`}
                onChange={(e) => {
                  setRawAge(e.target.value);
                  const v = Number(e.target.value);
                  set({ age: e.target.value !== "" && Number.isInteger(v) && v >= 18 && v <= 100 ? v : null });
                }}
                className={`num min-h-12 rounded-ui bg-card px-3 text-base text-ink ${ageBad || tooOld ? "border-2 border-bad" : "border border-line"}`} />
              {ageBad && <FieldError>{a.ageErr(maxAge)}</FieldError>}
              {tooOld && <FieldError>{a.tooOld(retireAge!, rule.working_days_before)}</FieldError>}
            </div>
            <SelectField label={a.sex} value={sex ?? ""} onChange={(v) => set({ sex: (v || "unspecified") as typeof choices.sex })}
              options={[{ value: "", label: a.sexPick }, { value: "male", label: t.v3.male }, { value: "female", label: t.v3.female }]} />
            <NumberField money label={a.savings} suffix="₸" value={choices.amount} min={1} help={t.ux.savingsHelp}
              onChange={(v) => v > 0 && set({ amount: v })} />
            <NumberField money label={a.opv} suffix="₸" value={contribution} help={a.opvHelp}
              error={opvBad ? a.opvMax(kzt(opvMax), meta.opv_rule.income_cap_mzp) : null}
              onChange={(v) => set({ opv: v })} />
          </div>
          <Fold summary={a.incomeTitle}>
            <div className="grid gap-4 sm:grid-cols-2">
              <NumberField label={a.growth} suffix="%" value={profile.contribution_growth} min={-100} max={1000}
                onChange={(v) => Number.isFinite(v) && v >= -100 && v <= 1000 && setProfile({ ...profile, contribution_growth: v })} />
              <NumberField label={a.growthFrom} value={profile.growth_from_month} min={1} max={horizon} help={a.growthFromHelp(horizon)}
                error={fromBad ? a.growthFromHelp(horizon) : null}
                onChange={(v) => setProfile({ ...profile, growth_from_month: v })} />
            </div>
          </Fold>
          <Fade busy={q.loading && ready} className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Tile label={a.tYears} value={p ? a.years(p.years_to_retirement) : "—"} />
            <Tile label={a.tContrib} value={p ? kzt(p.contributions_12m) : "—"} />
            <Tile label={a.tRatio} value={p ? pct(p.contributions_to_capital, 2) : "—"} />
            <Tile label={a.tAfter} value={p ? kzt(p.contribution_after_growth) : "—"} />
          </Fade>
          {p?.growth_capped && p.contribution_cap != null && <p className="text-xs text-steel">{a.opvCapped(kzt(p.contribution_cap))}</p>}
          <p className="text-xs text-steel">{a.retireFoot(rule.male, rule.female, rule.working_days_before)}</p>
          {ready && editing && <div><button type="button" className={btn.dark} onClick={() => setEditing(false)}>{ds.doneProfile}</button></div>}
        </Card>)}
      {ready && err}

      {/* ------------------------------------------------------------ 1 · approach, 2 · NBK share */}
      {ready && <>
        <div className="flex flex-col gap-3">
          <h2 className="text-[21px] font-bold">{ds.approach}</h2>
          <GoalPicker value={s.objective} onChange={(v) => setS({ ...s, objective: v })} />
        </div>
        <div className="flex flex-col gap-3">
          <h2 className="flex items-center gap-2 text-[21px] font-bold">{ds.nbkShare}<HelpTip>{ds.nbkShareTip}</HelpTip></h2>
          <div className="flex flex-wrap gap-2" role="radiogroup" aria-label={ds.nbkShare}>
            {presets.map((v) => (
              <button key={v} type="button" role="radio" aria-checked={s.nbrk === v} onClick={() => setS({ ...s, nbrk: v })}
                className={`lift-sm num min-h-12 min-w-[68px] rounded-full border-[1.5px] px-5 text-[16px] font-semibold
                  ${s.nbrk === v ? "border-navy bg-navy text-navy-fg dark:border-lime dark:bg-hero dark:text-hero-fg" : "border-line bg-card text-ink hover:border-steel"}`}>{share(v)}</button>))}
            {!presets.includes(s.nbrk) && <span className="num self-center text-[14px] text-ink-2">{share(s.nbrk)}</span>}
          </div>
        </div>
      </>}

      {/* ------------------------------------------------------------ your choice | personal recommendation */}
      {ready && d && (
        <Fade busy={q.loading} className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_360px]">
          <div className="flex flex-col gap-5 rounded-[var(--radius-card)] border border-line bg-card p-6 shadow-soft sm:p-7">
            <span className="text-[13px] font-semibold tracking-[0.06em] text-ink-2 uppercase">{ds.choiceTitle(ds.strategies[s.objective].name)}</span>
            {isFeasible(d) ? <>
              <FundList funds={d.funds} weights={d.weights} amounts={d.initial} />
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="rounded-[18px] bg-subtle px-5 py-4">
                  <div className="flex items-center gap-1.5 text-[13px] text-ink-2">{ds.avgYear}<HelpTip>{ds.avgTip}</HelpTip></div>
                  <div className="num mt-1 text-[26px] font-bold text-ink">{pct(d.annual_return, 1)}</div>
                </div>
                <div className="rounded-[18px] bg-subtle px-5 py-4">
                  <div className="flex items-center gap-1.5 text-[13px] text-ink-2">{ds.swing}<HelpTip>{ds.swingTip(pct(d.volatility, 1))}</HelpTip></div>
                  <div className="mt-1 text-[26px] font-bold text-ink">{level ? ds.swingLevels[level] : "—"}</div>
                </div>
              </div>
            </> : (
              <div className="flex flex-col gap-2 text-[16px] leading-relaxed text-ink-2">
                <b className="text-[20px] text-ink">{a.doNothingHero(share(d.nbrk))}</b>
                <p>{d.breach.includes("no_manager") ? a.doNothingNoManager(share(d.nbrk), share(d.private)) : a.doNothingText(share(d.nbrk), why(d.breach))}</p>
                {d.comparisons.benchmark.real_floor_ok != null && (
                  <p>{a.doNothingNbk(d.comparisons.benchmark.real_hist == null ? "—"
                    : pct(d.comparisons.benchmark.real_hist, 2, true), d.comparisons.benchmark.real_floor_ok,
                    s.limit == null ? null : d.comparisons.benchmark.limit_ok ?? null)}</p>)}
              </div>)}
          </div>
          <Recommendation />
        </Fade>)}
      {ready && d && <Disclaimer short />}

      {/* ------------------------------------------------------------ everything else, folded */}
      {ready && d && p && (
        <Advanced summary={ds.more}>
          <Card className="flex flex-col gap-5">
            <div className="flex flex-col gap-2">
              <h3 className="text-[17px] font-bold text-ink">{a.lossQ}</h3>
              <p className="text-[15px] leading-relaxed text-ink-2">{a.lossLead}</p>
              <LossPicker value={s.limit} onChange={(v) => setS({ ...s, limit: v })}
                examples={p.limit_examples} amount={choices.amount} />
            </div>
            <Fold summary={a.whyQ}>
              <div className="flex flex-col gap-3 text-[15px] leading-relaxed text-ink-2">
                <p>{a.whyIntro}</p>
                <ol className="flex flex-col gap-2.5">
                  {a.whyItems(pct(d.fx_stress.shock, 2), month(d.fx_stress.start), month(d.fx_stress.end)).map((text, i) => (
                    <li key={i} className="flex items-start gap-3">
                      <span aria-hidden="true" className="flex h-9 w-9 shrink-0 items-center justify-center rounded-ui border border-line bg-card text-ink-2">
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
                          strokeLinecap="round" strokeLinejoin="round">{SITUATION_ICONS[i]}</svg>
                      </span>
                      <span className="pt-1.5">{text}</span>
                    </li>))}
                </ol>
                <p className="text-sm text-steel">{a.whyOutro}</p>
              </div>
            </Fold>
          </Card>
          <Card className="flex flex-col gap-4">
            <h3 className="text-[17px] font-bold text-ink">{a.sharesTitle}</h3>
            <Excluded d={d} />
            <div className="flex flex-col gap-3">
              {d.cards.map((c) => <ShareCard key={c.nbrk} c={c} on={s.nbrk === c.nbrk} limit={s.limit}
                onPick={() => setS({ ...s, nbrk: c.nbrk })} />)}
            </div>
            <div className="flex flex-col gap-2">
              <div className="flex items-center justify-between gap-3">
                <label htmlFor="adv-nbrk" className="text-sm font-medium text-ink">{a.custom}</label>
                <span className="num text-sm font-semibold text-ink">{share(s.nbrk)}</span>
              </div>
              <Range id="adv-nbrk" value={s.nbrk} min={0} max={100} step={1} label={a.custom}
                onChange={(v) => setS({ ...s, nbrk: v })} />
              <SplitBar nbrk={d.nbrk} priv={d.private} />
              <p className="text-xs text-steel">{a.customNote(share(d.private))}</p>
            </div>
          </Card>
          <WindowNote d={d} />
          <Comparisons d={d} />
          {isFeasible(d) && <Currency d={d} />}
          <InflationField value={s.inflation} onChange={(v) => setS({ ...s, inflation: v })} />
          {isFeasible(d) && <FxEffect d={d} change={s.fx_change} onChange={(v) => setS({ ...s, fx_change: v })} />}
          <Excluded d={d} />
          {isFeasible(d) && d.year && (
            <Card className="flex flex-col gap-4">
              <div>
                <h3 className="text-[17px] font-bold text-ink">{a.yearTitle(d.year.months)} · {month(d.year.month)}</h3>
                <p className="mt-1 text-sm text-steel">{a.yearLead} {a.growthScenario(month(d.history.start), month(d.history.end))}</p>
              </div>
              <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
                <Tile label={a.yearTotal} value={kzt(d.year.total)} />
                <Tile label={a.yearContrib} value={kzt(d.year.contributions)} />
                <Tile label={a.yearShare} value={a.yearShareVal(pct(d.year.weights_now[0], 1), pct(d.weights[0], 1))} />
                <Tile label={a.yearTransfer} value={kzt(d.year.transfer)} />
              </div>
              <p className="text-sm text-steel">{a.yearNote}</p>
            </Card>)}
          <Card className="flex flex-col gap-3">
            <h3 className="text-[17px] font-bold text-ink">{a.method}</h3>
            <p className="text-sm text-ink-2">{a.explanation(month(d.history.start), month(d.history.end), day(d.usd_as_of),
              num(d.history.shrinkage, 2))}</p>
            <p className="text-sm text-steel">{a.openParams}</p>
            <a className="text-sm font-medium text-ink underline" href="/api/advisor/scenarios.xlsx">{a.excel}</a>
          </Card>
          {isFeasible(d) && <Card>
            <h3 className="mb-3 text-[17px] font-bold text-ink">{a.stress}</h3>
            <Table head={[a.stress, a.outcome]} align={["l", "r"]} rows={[
              [a.worst, pct(d.worst, 2) + " · " + kzt(d.loss)],
              ...STRESSES.slice(0, 3).map((k, i) => [`${a.shocks[i]} (${a.expert})`, pct(d.stresses[k], 2)]),
              [`${a.fxStressLabel(d.fx_stress.horizon_months, d.fx_stress.percentile, month(d.fx_stress.start),
                month(d.fx_stress.end))} (USD/KZT ${pct(d.fx_stress.shock, 2)})`, pct(d.stresses.fx_down, 2)],
              [a.usd, pct(d.usd_share, 2)],
            ]} />
            <p className="mt-3 text-sm text-steel">{a.assumptions}</p>
          </Card>}
          {isFeasible(d) && <Card className="flex flex-col gap-4">
            <h3 className="text-[17px] font-bold text-ink">{a.forecast(p.horizon_months)}</h3>
            <p className="text-sm text-steel">{a.growthScenario(month(d.history.start), month(d.history.end))}</p>
            <Table head={[a.forecast(p.horizon_months), a.outcome]} rows={[
              [a.capital, kzt(d.total)], [a.inflow, kzt(d.contributions)],
              [a.income, kzt(d.investment_income)], [a.endShare, pct(d.final_weights[0], 2)],
              [a.transfer, kzt(d.transfer)],
            ]} />
            {d.months.length > 0 && <>
              <Table head={[a.manager, a.balance, a.weight, a.endTarget, a.transfer]} rows={d.funds.map((fund, i) => ({ fund, i }))
                .filter(({ i }) => d.weights[i] > 0).map(({ fund, i }) =>
                [names[fund], kzt(d.months[d.months.length - 1].balances[i]), pct(d.final_weights[i], 2),
                  kzt(d.targets[i]), i ? kzt(d.transfers[i - 1]) : "—"])} />
              <Table head={[a.month, ...d.funds.filter((_, i) => d.weights[i] > 0).map((fund) => names[fund]), a.inflow, a.capital]}
                rows={d.months.map((row) => [month(row.month), ...row.balances.filter((_, i) => d.weights[i] > 0).map((b) => kzt(b)),
                  kzt(row.contribution), kzt(row.total)])} />
            </>}
          </Card>}
          <Card>
            <h3 className="mb-3 text-[17px] font-bold text-ink">{a.cardDoc}</h3>
            <RuleCard card={meta.advisor_rule_card} source={a.cardDocSrc} />
          </Card>
        </Advanced>)}
      {ready && !d && !q.error && <Loading rows={2} />}
    </section>
  );
}
