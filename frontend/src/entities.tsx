// Product v3: companies from the register (config/ipm_registry.yaml via /api/meta), the saver's eligibility
// (/api/eligibility) and the shared pieces that show them. No names, colours or legal facts are written
// here: every one comes from the API. No calculation either — counts and statuses come from the core.
import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, type Eligibility, type Entity, type I18nText, type Status } from "./api";
import { Card, FieldError, Fold, HelpTip, NumberField, StepTitle } from "./components/ui";
import { month } from "./format";
import { useLang, useT } from "./i18n";
import { useAsync, useChoices, useMixRequest, type Sex } from "./state";
import { useTheme } from "./theme";

// ------------------------------------------------------------------ colours and line styles

export type LineStyle = { stroke: string; width: number; dash?: string; opacity: number };

/** {key: entity}, and the line style of each fund for the current theme and the saver's status. */
export function useEntities() {
  const { meta } = useChoices();
  const { theme } = useTheme();
  const elig = useEligibility();
  return useMemo(() => {
    const byKey = Object.fromEntries(meta.entities.map((e) => [e.data_key, e])) as Record<string, Entity>;
    const colour = (k: string) => {
      const e = byKey[k];
      return e ? (theme === "dark" ? e.colour_dark : e.colour) : "currentColor";
    };
    const style = (k: string): LineStyle => {
      const e = byKey[k];
      const st = elig.data?.statuses[k]?.status;
      const width = e?.line_width ?? 2;
      if (st === "unavailable_age") return { stroke: colour(k), width, dash: "5 4", opacity: 0.5 };
      return { stroke: colour(k), width, opacity: 1 };
    };
    const scenario = theme === "dark" ? meta.registry.scenario_colour_dark : meta.registry.scenario_colour;
    return { byKey, colour, style, scenario };
  }, [meta, theme, elig.data]);
}

/** Text from the register in the interface language (English is the reference). */
export function useRegText() {
  const { lang } = useLang();
  return (en: string | null | undefined, i18n?: I18nText) =>
    (lang !== "en" && i18n?.[lang as "ru" | "kk"]) || en || "";
}

// ------------------------------------------------------------------ eligibility (shared by every page)

type EligState = { data?: Eligibility; error?: unknown; loading: boolean };
const EligContext = createContext<EligState>({ loading: true });

export function EligibilityProvider({ children }: { children: ReactNode }) {
  const { choices } = useChoices();
  const [age, setAge] = useState(choices.age);
  useEffect(() => { const id = setTimeout(() => setAge(choices.age), 250); return () => clearTimeout(id); }, [choices.age]);
  const valid = age != null && age >= 18 && age <= 100 ? age : null;
  const q = useAsync(() => api.eligibility({ age: valid, sex: choices.sex }), [valid, choices.sex]);
  return <EligContext.Provider value={q}>{children}</EligContext.Provider>;
}

export function useEligibility() { return useContext(EligContext); }

export function Unverified() {
  const t = useT();
  return <span title={t.v3.unverifiedTip} className="ml-1 rounded-full border border-dashed border-fog px-1.5 text-xs font-medium text-steel">{t.v3.unverified}</span>;
}

/** Only exceptions are shown ("age limit", "closed"), as a plain line with an icon — "available" needs no label. */
export function StatusBadge({ k }: { k: string }) {
  const t = useT();
  const s = useEligibility().data?.statuses[k];
  if (!s || s.status === "available") return null;
  const tone = s.status === "closed_to_new_transfers" ? "text-bad"
    : s.status === "unavailable_age" || s.status === "no_data" ? "text-steel" : "text-warn";
  return (
    <span className={`inline-flex items-start gap-1.5 text-sm font-medium ${tone}`}>
      <svg className="mt-0.5 shrink-0" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
        <path d="M12 3.5 2.5 20h19L12 3.5Z" strokeLinejoin="round" /><path d="M12 10v4.5M12 17.2v.3" strokeLinecap="round" /></svg>
      {t.v3.status[s.status]}
    </span>);
}

/** One line saying why (filled from the register values, in the interface language). */
export function StatusReason({ k }: { k: string }) {
  const t = useT();
  const text = useRegText();
  const { byKey } = useEntities();
  const s = useEligibility().data?.statuses[k];
  if (!s) return null;
  const p = s.params as Record<string, number>;
  const e = byKey[k];
  let line: ReactNode = null;
  if (s.status === "unavailable_age") line = t.v3.ageRule(p.male, p.female);
  else if (s.status === "depends_on_sex" || s.status === "age_unknown") line = t.v3.dependsRule(p.male, p.female);
  else if (s.status === "closed_to_new_transfers") line = <>{text(e?.status_note, e?.status_note_i18n)} {t.v3.historyOnly}</>;
  else if (e?.kind === "benchmark") line = t.v3.benchmarkNote;
  if (!line) return null;
  return <p className={`text-sm leading-snug ${s.status === "closed_to_new_transfers" ? "text-bad" : "text-steel"}`}>
    {line}{!s.verified && e?.kind !== "benchmark" && <Unverified />}</p>;
}

/** The mix, debounced, shared by the Mix page and the Compare chart. */
export function useMix() {
  const elig = useEligibility().data;
  const req = useMixRequest((k) => elig?.statuses[k]?.allocatable ?? false);
  const body = JSON.stringify(req);
  const [deb, setDeb] = useState(body);
  useEffect(() => { const id = setTimeout(() => setDeb(body), 300); return () => clearTimeout(id); }, [body]);
  const q = useAsync(() => elig ? api.mix(JSON.parse(deb)) : Promise.resolve(undefined), [deb, !!elig]);
  return { ...q, active: req.active, pending: deb !== body };
}


// ------------------------------------------------------------------ step 1: who are you?

export function Step1() {
  const { choices, set } = useChoices();
  const t = useT();
  const summary = useEligibility().data?.summary;
  const [raw, setRaw] = useState(choices.age == null ? "" : String(choices.age));
  const sexes: Sex[] = ["male", "female", "unspecified"];
  const bad = raw !== "" && (choices.age == null);
  // Sex is asked only when it changes the answer (the age falls between the men's and women's limits)
  const needSex = choices.sex !== "unspecified" || (summary?.depends_on_sex ?? 0) > 0;
  return (
    <div className="flex flex-col gap-4">
      <StepTitle n="1" title={t.ux.s1Title} lead={t.ux.s1Lead} />
      <div className="flex flex-wrap items-start gap-x-6 gap-y-4">
        <div className="flex w-32 flex-col gap-1.5">
          <div className="flex items-center gap-1.5">
            <label htmlFor="age" className="text-sm font-medium text-steel">{t.v3.ageLabel}</label>
            <HelpTip>{t.ux.ageHelp}</HelpTip>
          </div>
          <input id="age" type="number" inputMode="numeric" min={18} max={100} value={raw} required
            aria-invalid={bad} aria-describedby={bad ? "age-err" : undefined} placeholder="18–100"
            onChange={(e) => {
              setRaw(e.target.value);
              const n = Number(e.target.value);
              set({ age: e.target.value !== "" && Number.isInteger(n) && n >= 18 && n <= 100 ? n : null });
            }}
            className={`num min-h-11 rounded-ui bg-card px-3 text-base text-ink ${bad ? "border-2 border-bad" : "border border-line"}`} />
          {bad && <FieldError id="age-err">{t.ux.ageError}</FieldError>}
        </div>
        <div className="w-64">
          <NumberField money label={t.controls.savings} suffix="₸" value={choices.amount} min={1} help={t.ux.savingsHelp}
            onChange={(v) => v > 0 && set({ amount: v })} />
        </div>
        {needSex && (
          <div className="flex min-w-0 flex-col gap-1.5">
            <span id="sex-label" className="text-sm font-medium text-steel">{t.v3.sexLabel}</span>
            <div role="radiogroup" aria-labelledby="sex-label" className="inline-flex max-w-full overflow-x-auto rounded-ui border border-line bg-card">
              {sexes.map((s) => (
                <button key={s} type="button" role="radio" aria-checked={choices.sex === s} onClick={() => set({ sex: s })}
                  className={`min-h-10 border-r border-line px-3.5 text-sm font-medium whitespace-nowrap last:border-r-0 transition-colors
                    ${choices.sex === s ? "bg-subtle font-semibold text-ink shadow-[inset_0_-2px_0_var(--c-ink)]" : "text-ink-2 hover:bg-subtle"}`}>{t.v3[s]}</button>))}
            </div>
            <span className="max-w-xs text-xs text-steel">{t.ux.sexWhy}</span>
          </div>)}
      </div>
      {choices.age == null && !bad && <p className="text-sm text-ink-2">{t.v3.agePrompt}</p>}
    </div>
  );
}

// ------------------------------------------------------------------ step 2: company picker

export function EligibilitySummary() {
  const t = useT();
  const { choices } = useChoices();
  const s = useEligibility().data?.summary;
  if (!s || choices.age == null) return null;
  return <p className="text-sm font-medium text-ink">{t.v3.summary(s.available, s.managers, s.unavailable_age, s.closed, s.depends_on_sex)}</p>;
}

/** The company logo from the register (frontend/public/logos/), or its colour dot when there is none. */
export function Logo({ e, size = 28, dim = false }: { e: Entity; size?: number; dim?: boolean }) {
  const { colour } = useEntities();
  const [broken, setBroken] = useState(false);
  const box = { width: size, height: size };
  if (!e.logo || broken) {
    return <span aria-hidden="true" className="flex shrink-0 items-center justify-center" style={box}>
      <span className="h-3 w-3 rounded-full" style={{ background: colour(e.data_key) }} /></span>;
  }
  return <img src={e.logo} alt="" aria-hidden="true" onError={() => setBroken(true)} style={box}
    className={`shrink-0 rounded-md bg-white object-contain p-0.5 ${dim ? "opacity-60 grayscale" : ""}`} />;
}

/** Statuses that cannot receive savings: these companies go to the folded "not available" group. */
const LOCKED_GROUP: Status[] = ["unavailable_age", "closed_to_new_transfers", "no_data"];

export function Picker() {
  const { meta, choices, set, toggle } = useChoices();
  const t = useT();
  const { colour } = useEntities();
  const elig = useEligibility().data;
  const [hint, setHint] = useState<string | null>(null);
  const st = (k: string) => elig?.statuses[k]?.status;
  const name = (e: Entity) => (e.kind === "benchmark" ? t.common.bench : e.display_name);
  const open = meta.entities.filter((e) => !LOCKED_GROUP.includes(st(e.data_key) as Status));
  const locked = meta.entities.filter((e) => LOCKED_GROUP.includes(st(e.data_key) as Status));
  const available = open.filter((e) => st(e.data_key) === "available").map((e) => e.data_key);
  const conservative = open.filter((e) => e.kind === "benchmark"
    || (st(e.data_key) === "available" && e.portfolio_type === "conservative")).map((e) => e.data_key);
  const consOn = choices.selected.length > 0 && [...choices.selected].sort().join() === [...conservative].sort().join();
  const btn = "min-h-9 rounded-ui border px-3 text-sm font-medium whitespace-nowrap transition-colors disabled:opacity-45";
  const idle = "border-line bg-card text-ink-2 hover:bg-subtle";
  const hintEntity = locked.find((e) => e.data_key === hint);
  const text = useRegText();
  const rule = meta.transfer_rule;
  // Once the age is known, tick every company the saver can move to (once per session, never after that)
  useEffect(() => {
    if (choices.autoPicked || choices.age == null || elig?.age !== choices.age) return;
    // A company with less than a year of history would shrink everybody's common window (DECISIONS #29): not auto-ticked
    const longEnough = available.filter((k) => (meta.entities.find((e) => e.data_key === k)?.coverage?.months ?? 0) >= 12);
    set({ selected: [...choices.selected, ...longEnough], autoPicked: true });
  }, [elig, choices.age, choices.autoPicked]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="flex flex-col gap-4">
      <StepTitle n="2" title={t.ux.s2Title} lead={t.ux.s2Lead}
        help={<>{t.ux.ipmHelp}<span className="mt-2 block">{t.ux.transferHelp(text(rule.statement, rule.statement_i18n))}</span></>} />
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-sm text-steel">{t.ux.moreActions}</span>
        <button type="button" onClick={() => set({ selected: available })} disabled={!available.length}
          className={`${btn} ${idle}`}>{t.v3.selectAvailable}</button>
        <button type="button" aria-pressed={consOn} onClick={() => set({ selected: conservative })}
          className={`${btn} ${consOn ? "border-ink bg-subtle text-ink" : idle}`}>{t.v3.onlyConservative}</button>
        <button type="button" onClick={() => set({ selected: [] })} className={`${btn} ${idle}`}>{t.v3.clear}</button>
      </div>
      <EligibilitySummary />
      <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
        {open.map((e) => {
          const k = e.data_key;
          const on = choices.selected.includes(k);
          const id = `pick-${k}`;
          const s = st(k);
          return (
            <li key={k} title={e.kind === "benchmark" ? t.v3.benchmarkNote : undefined}
              style={{ borderLeftColor: colour(k) }}
              className={`flex flex-col gap-1.5 rounded-ui border border-l-4 px-2.5 py-2 transition-colors
                ${on ? "border-ink bg-subtle ring-1 ring-ink" : "border-line bg-card hover:bg-subtle"}`}>
              <label htmlFor={id} className="flex cursor-pointer items-center gap-2">
                <input id={id} type="checkbox" checked={on} onChange={() => toggle(k)} className="h-5 w-5 shrink-0 accent-current" />
                <Logo e={e} />
                <span className="min-w-0">
                  <span className="block truncate text-sm font-medium leading-5 text-ink">{name(e)}</span>
                  {e.portfolio_type && <span className="block text-xs leading-4 text-steel">{t.v3.type[e.portfolio_type] ?? e.portfolio_type}</span>}
                  {!e.coverage && <span className="block text-xs leading-4 text-steel">{t.v3.status.no_data}</span>}
                </span>
              </label>
              {e.kind === "benchmark" ? (
                <span className="flex items-center gap-1.5 text-sm font-medium text-ink-2">{t.ux.hereNow}<HelpTip>{t.ux.enpfHelp}</HelpTip></span>
              ) : <StatusBadge k={k} />}
              {s !== "available" && e.kind !== "benchmark" && <StatusReason k={k} />}
            </li>);
        })}
      </ul>
      {locked.length > 0 && (
        <Fold summary={t.v3.unavailableGroup(locked.length)}>
          <div>
            <ul className="flex flex-wrap gap-2">
              {locked.map((e) => {
                const k = e.data_key;
                const on = choices.selected.includes(k);
                const s = st(k) as string;
                return (
                  <li key={k}>
                    <button type="button" id={`pick-${k}`} aria-pressed={on} aria-describedby={hint === k ? "locked-hint" : undefined}
                      onClick={() => toggle(k)} onMouseEnter={() => setHint(k)} onMouseLeave={() => setHint(null)}
                      onFocus={() => setHint(k)} onBlur={() => setHint(null)}
                      className={`inline-flex min-h-9 items-center gap-1.5 rounded-ui border py-1 pl-1.5 pr-3 text-sm transition-colors
                        ${on ? "border-ink bg-card text-ink" : "border-transparent bg-card text-ink-2 hover:border-line"}`}>
                      <Logo e={e} size={22} dim={!on} />
                      {name(e)} ({t.v3.short[s] ?? s}{s === "closed_to_new_transfers" && <span aria-hidden="true"> ⓘ</span>})
                    </button>
                  </li>);
              })}
            </ul>
            {hintEntity && (
              <div id="locked-hint" role="tooltip" className="mt-2 max-w-sm rounded-ui bg-card px-3 py-2">
                <StatusReason k={hintEntity.data_key} />
              </div>)}
          </div>
        </Fold>)}
    </div>
  );
}

// ------------------------------------------------------------------ red banner for closed managers

export function ClosedBanner() {
  const { meta, choices } = useChoices();
  const t = useT();
  const text = useRegText();
  const elig = useEligibility().data;
  const closed = meta.entities.filter((e) => choices.selected.includes(e.data_key)
    && elig?.statuses[e.data_key]?.status === "closed_to_new_transfers");
  if (!closed.length) return null;
  return (
    <div className="flex flex-col gap-2">
      {closed.map((e) => (
        <div key={e.data_key} role="alert" className="flex gap-3 rounded-ui border border-bad bg-bad/10 px-4 py-3 text-sm text-bad">
          <span aria-hidden="true" className="font-bold">⚠</span>
          <div>
            <b className="font-semibold">{e.display_name} · {t.v3.status.closed_to_new_transfers}.</b>{" "}
            {text(e.status_note, e.status_note_i18n)} {t.v3.historyOnly}
            {!e.verified && <Unverified />}
            {e.source && <span className="mt-0.5 block text-xs opacity-80">{t.v3.source}: {e.source}</span>}
          </div>
        </div>))}
    </div>
  );
}

/** "Window: … (n months), limited by X" + "Drop X" (common window computed by the core). */
export function WindowLine({ w }: { w: { start: string; end: string; months?: number; limited_by?: string | null } }) {
  const { meta, choices, set } = useChoices();
  const t = useT();
  const lim = w.limited_by ? meta.entities.find((e) => e.data_key === w.limited_by) : undefined;
  const name = lim ? (lim.kind === "benchmark" ? t.common.bench : lim.display_name) : "";
  return (
    <div className="num flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-steel">
      <span>{t.v3.window(month(w.start), month(w.end), w.months ?? 0)}{lim && t.v3.limitedBy(name)}</span>
      {lim && (
        <button type="button" onClick={() => set({ selected: choices.selected.filter((k) => k !== lim.data_key) })}
          className="rounded-ui border border-line bg-card px-2 py-1 text-xs font-medium text-ink hover:bg-subtle">{t.v3.drop(name)}</button>)}
    </div>
  );
}

export function WhoAndWhat() {
  return <Card className="flex flex-col gap-6"><Step1 /><Picker /></Card>;
}
