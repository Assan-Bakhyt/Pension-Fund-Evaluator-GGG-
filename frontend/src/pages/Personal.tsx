// Personalized Strategy tab (queue 1 of the brief, DECISIONS #58): 1 about you -> 2 preferences -> 3 portfolio.
// Every number comes from POST /api/advisor with objective "personal" (pfe.core.profile); this file only renders
// and formats. The client profile (age, sex, savings, OPV / salary, employment) is shared with the Strategy tab
// for the session only (state.tsx), never stored.
import { useEffect, useId, useRef, useState } from "react";
import { api, DataMissing, Refused, type FilterRows, type Personal as R, type PersonalIn, type PersonalPortfolio } from "../api";
import { Advanced, Badge, Card, ErrorBox, FieldError, Fade, Fold, HelpTip, Loading, NumberField, PageHeader, ResultHero,
  Segmented, SelectField, StepTitle, Table } from "../components/ui";
import { Logo, useEntities } from "../entities";
import { kzt, month, num, pct, share } from "../format";
import { useNames, useT } from "../i18n";
import { useAsync, useChoices, useDebounced } from "../state";
import { DataMissingBox, IconTile, LossPicker, OptionCard, primary, secondary, Tile, WindowNote } from "./Advisor";

const SCORES = [0, 0.5, 1];
const PRESETS = Array.from({ length: 21 }, (_, i) => i * 5);
const FILTERS = ["real_floor", "loss_limit", "recovery"] as const;
const STRESSES = ["private_down", "nbrk_down", "market_crisis", "fx_down"];

/** One risk question as three radio cards (scores 0 / 0.5 / 1). */
function Question({ q, answers, value, onChange }: { q: string; answers: string[]; value: number | null; onChange: (v: number) => void }) {
  const name = useId();
  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="mb-2 text-[17px] font-medium text-ink">{q}</legend>
      <div className="grid gap-3 sm:grid-cols-3">
        {answers.map((text, i) => (
          <OptionCard key={i} name={name} on={value === SCORES[i]} onPick={() => onChange(SCORES[i])} title={text}
            visual={(on) => <IconTile on={on}><text x="12" y="16" textAnchor="middle" fontSize="11" stroke="none"
              fill="currentColor">{i + 1}</text></IconTile>}>{""}</OptionCard>))}
      </div>
    </fieldset>);
}

/** Bar "future contributions HCR / already saved 1 − HCR" (both shares from the core). */
function CapitalBar({ hcr, saved }: { hcr: number; saved: number }) {
  const p = useT().ps;
  const { scenario, colour } = useEntities();
  const { meta } = useChoices();
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center gap-2"><h3 className="text-[17px] font-medium text-ink">{p.barTitle}</h3>
        <HelpTip>{p.barHelp}</HelpTip></div>
      <div className="flex h-7 w-full overflow-hidden rounded-ui bg-subtle" role="img"
        aria-label={`${p.barFuture(pct(hcr, 0))}, ${p.barSaved(pct(saved, 0))}`}>
        <span style={{ width: `${hcr * 100}%`, background: scenario }} />
        <span style={{ width: `${saved * 100}%`, background: colour(meta.benchmark.key) }} />
      </div>
      <div className="num flex flex-wrap justify-between gap-2 text-sm text-ink-2">
        <span>{p.barFuture(pct(hcr, 0))}</span><span>{p.barSaved(pct(saved, 0))}</span>
      </div>
    </div>);
}

/** Target weights and amounts, one row per fund. */
function Weights({ d, amount }: { d: R; amount: number }) {
  const p = useT().ps;
  const names = useNames();
  const { byKey, colour } = useEntities();
  const w = d.weights!;
  return (
    <Card className="flex flex-col gap-4">
      <h3 className="text-[17px] font-medium text-ink">{p.weightsTitle}</h3>
      <div className="flex h-9 w-full overflow-hidden rounded-ui bg-subtle" role="img"
        aria-label={d.funds.map((k, i) => `${names[k]} ${pct(w[i], 0)}`).join(", ")}>
        {d.funds.map((k, i) => w[i] > 0 && (
          <span key={k} className="num flex items-center justify-center border-r-2 border-card text-xs font-semibold text-white last:border-r-0"
            style={{ width: `${w[i] * 100}%`, background: colour(k) }}>{w[i] >= 0.07 ? pct(w[i], 0) : ""}</span>))}
      </div>
      <Table head={p.weightsHead} align={["l", "r", "r"]} rows={[
        ...d.funds.map((k, i) => [
          <span key="n" className={`flex items-center gap-2 ${w[i] > 0 ? "" : "opacity-55"}`}>
            {byKey[k] && <Logo e={byKey[k]} size={22} dim={!w[i]} />}{names[k]}</span>,
          <span key="w" className={w[i] > 0 ? "font-semibold text-ink" : ""}>{pct(w[i], 0)}</span>, kzt(d.amounts![i])]),
        [<b key="t" className="font-semibold text-ink">{p.total}</b>, pct(1, 0), <b key="a" className="font-semibold text-ink">{kzt(amount)}</b>],
      ]} />
    </Card>);
}

/** PASS / FAIL / not applied of one filter. */
function Verdict({ f, k }: { f: FilterRows | undefined | null; k: typeof FILTERS[number] }) {
  const p = useT().ps;
  if (!f) return <>—</>;
  const row = f[k];
  if ("applied" in row && !row.applied) return <span className="text-steel">{p.notApplied}</span>;
  return row.pass ? <Badge tone="good">{p.pass}</Badge> : <Badge tone="bad">{p.fail}</Badge>;
}

function allPass(f: FilterRows | undefined | null) {
  return f ? FILTERS.every((k) => f[k].pass) : null;
}

/** The recommendation next to 100% NBK and the same target without the filters. */
function Comparison({ d }: { d: R }) {
  const p = useT().ps;
  const v = (x: number | null | undefined, sign = false) => (x == null ? "—" : pct(x, 2, sign));
  const ok = (f: FilterRows | null | undefined) => {
    const a = allPass(f);
    return a == null ? "—" : a ? <Badge tone="good">{p.pass}</Badge> : <Badge tone="bad">{p.fail}</Badge>;
  };
  const row = (name: string, x: PersonalPortfolio | null | undefined, f: FilterRows | null | undefined) =>
    [name, v(x?.expected_return), v(x?.volatility), v(x?.real_hist, true), v(x?.worst), ok(f)];
  const nb = d.nbrk_check!;
  const rec = d.investment_decision === "KEEP_ENPF" ? nb : d.selected;
  return (
    <Card className="flex flex-col gap-3">
      <div>
        <h3 className="text-[17px] font-medium text-ink">{p.cmpTitle}</h3>
        <p className="mt-1 text-sm text-steel">{p.cmpLead}</p>
      </div>
      <Table head={p.cmpHead} align={["l", "r", "r", "r", "r", "r"]} rows={[
        ...(rec ? [row(p.cmpChosen, rec, d.investment_decision === "KEEP_ENPF" ? nb.filters : d.filter_results)] : []),
        row(p.cmpNbk, nb, nb.filters),
        ...(d.no_filter ? [row(p.cmpNoFilter, d.no_filter, d.no_filter.filters)] : []),
      ]} />
      {d.delta_expected != null && <p className="text-sm text-steel">{p.deltaLine(pct(d.delta_expected, 2, true))}</p>}
    </Card>);
}

/** Main message: the investment decision, why, and what the client actually does with the current split. */
function Hero({ d }: { d: R }) {
  const p = useT().ps;
  const filterNames = p.filterNames;
  const label = p.decision[d.investment_decision!];
  if (d.investment_decision === "INFEASIBLE") {
    const why = d.breach.map((b) => p.breach[b] ?? b).join("; ");
    return <ResultHero label={label} items={[]}>{p.infeasibleText(why)}</ResultHero>;
  }
  const keep = d.investment_decision === "KEEP_ENPF";
  const x = keep ? d.nbrk_check! : d.selected!;
  const reasons = (d.decision_reasons ?? []).map((r) => {
    const [code, detail] = r.split(":");
    if (keep) return p.keepText[code] ?? code;
    return p.reason(code, detail ? (filterNames[detail] ?? detail) : null);
  });
  return (
    <ResultHero label={label} items={[
      { label: p.heroReturn, value: pct(x.expected_return, 2), strong: true },
      { label: p.heroVol, value: pct(x.volatility, 2) },
      { label: p.heroReal, value: pct(x.real_hist, 2, true) },
    ]}>
      {reasons.map((r, i) => <p key={i} className={i ? "mt-2" : ""}>{r}</p>)}
      {keep && <p className="mt-2">{d.rebalance == null ? p.keepUnknown
        : d.rebalance.turnover < 1e-9 ? p.keepHeld : p.keepMove(kzt(d.rebalance.amount))}</p>}
      <p className="mt-2 text-[14px] font-normal opacity-90">{p.heroNote}</p>
    </ResultHero>);
}

export default function Personal() {
  const { meta, choices, set } = useChoices();
  const p = useT().ps;
  const names = useNames();

  // ---------------------------------------------------------------- step 1: about you (shared session profile)
  const [rawAge, setRawAge] = useState(choices.age == null ? "" : String(choices.age));
  const n = Number(rawAge);
  const ageOk = rawAge !== "" && Number.isInteger(n) && n >= 18 && n <= 100;
  const typed = choices.incomeMode === "salary" ? choices.salary : choices.opv;
  const contribOk = !choices.employed || typed > 0;
  const [useCurrent, setUseCurrent] = useState(false);
  const [current, setCurrent] = useState<Record<string, number>>({ NBRK: 100 });

  // ---------------------------------------------------------------- step 2: preferences
  const [answers, setAnswers] = useState<(number | null)[]>([null, null, null]);
  const [limit, setLimit] = useState<number | null>(null);
  const [nbrkMode, setNbrkMode] = useState<"auto" | "manual">("auto");
  const [nbrk, setNbrk] = useState(25);
  const answered = answers.every((a) => a != null);

  const [step, setStep] = useState(1);
  const ready = ageOk && choices.amount >= 0 && contribOk;
  const body: PersonalIn | null = ready ? {
    objective: "personal", age: n, sex: choices.sex, amount: choices.amount, income_mode: choices.incomeMode,
    contribution: choices.opv, salary: choices.salary, still_employed: choices.employed,
    rt_answers: answered ? (answers as number[]) : null, limit, nbrk_mode: nbrkMode, nbrk,
    current_weights: useCurrent ? current : null,
  } : null;
  const key = useDebounced(JSON.stringify(body), 300);
  const q = useAsync(() => (key === "null" ? Promise.resolve(undefined) : api.personal(JSON.parse(key))), [key]);
  const d = ready ? q.data : undefined;
  const refs = [useRef<HTMLDivElement>(null), useRef<HTMLDivElement>(null), useRef<HTMLDivElement>(null)];
  const go = (next: number) => {
    setStep(next);
    requestAnimationFrame(() => refs[next - 1].current?.scrollIntoView({ behavior: "smooth", block: "start" }));
  };
  useEffect(() => { if (!ready && step > 1) setStep(1); }, [ready]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (!answered && step > 2) setStep(2); }, [answered]); // eslint-disable-line react-hooks/exhaustive-deps

  const rp = d?.risk_profile;
  const cs = d?.contribution_summary;
  const stop = d?.investment_decision === "PAYOUT" || d?.investment_decision === "DATA_MISSING";
  const missing = q.error instanceof DataMissing ? q.error : null;
  const err = missing ? <DataMissingBox e={missing} />
    : q.error instanceof Refused ? <FieldError>{p.refused} {q.error.message}</FieldError>
    : q.error ? <ErrorBox error={q.error} /> : null;
  const excluded = d?.excluded ?? [];

  return (
    <div className="flex flex-col gap-6">
      <PageHeader eyebrow={p.eyebrow(month(meta.as_of))} title={p.title} lead={p.lead} />

      {/* ------------------------------------------------------------ 1 · about you */}
      <div ref={refs[0]} className="scroll-mt-24">
        <Card className="flex flex-col gap-5">
          <StepTitle n="1" title={p.p1Title} lead={p.p1Lead} />
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="flex flex-col gap-1.5">
              <label htmlFor="ps-age" className="text-sm font-medium text-steel">{p.age}</label>
              <input id="ps-age" type="number" inputMode="numeric" min={18} max={100} value={rawAge} placeholder="18–100"
                aria-invalid={rawAge !== "" && !ageOk}
                onChange={(e) => {
                  setRawAge(e.target.value);
                  const v = Number(e.target.value);
                  set({ age: e.target.value !== "" && Number.isInteger(v) && v >= 18 && v <= 100 ? v : null });
                }}
                className={`num min-h-11 rounded-ui bg-card px-3 text-base text-ink ${rawAge !== "" && !ageOk ? "border-2 border-bad" : "border border-line"}`} />
              {rawAge !== "" && !ageOk && <FieldError>{p.ageErr}</FieldError>}
            </div>
            <SelectField label={p.sex} value={choices.sex} onChange={(v) => set({ sex: v as typeof choices.sex })}
              options={[{ value: "male", label: p.male }, { value: "female", label: p.female }, { value: "unspecified", label: p.sexNone }]} />
            <NumberField money label={p.savings} suffix="₸" value={choices.amount} min={0}
              onChange={(v) => Number.isFinite(v) && v >= 0 && set({ amount: v })} />
            <Segmented label={p.employed} value={choices.employed ? "yes" : "no"}
              options={[{ value: "yes", label: p.yes }, { value: "no", label: p.no }]}
              onChange={(v) => set({ employed: v === "yes" })} />
            {choices.employed ? <>
              <Segmented label={p.incomeMode} value={choices.incomeMode}
                options={[{ value: "opv", label: p.modeOpv }, { value: "salary", label: p.modeSalary }]}
                onChange={(v) => set({ incomeMode: v })} />
              {choices.incomeMode === "opv"
                ? <NumberField money label={p.opv} suffix="₸" value={choices.opv} min={0}
                    error={choices.opv > 0 ? null : p.needContribution} onChange={(v) => set({ opv: v })} />
                : <NumberField money label={p.salary} suffix="₸" value={choices.salary} min={0} help={p.salaryHelp}
                    error={choices.salary > 0 ? null : p.needContribution} onChange={(v) => set({ salary: v })} />}
            </> : <p className="self-end text-sm text-steel">{p.notWorking}</p>}
          </div>
          <Fade busy={q.loading && ready} className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Tile label={p.tYears} value={rp && !stop ? p.yearsVal(rp.years) : "—"} />
            <Tile label={p.tRetire} value={d ? String(d.retirement.retire_age) : "—"} />
            <Tile label={p.tOpv} value={cs ? kzt(cs.monthly) : "—"} />
            <Tile label={p.tYear} value={cs ? kzt(cs.annual) : "—"} />
          </Fade>
          {cs?.capped && cs.cap != null && <p className="text-sm text-warn">{p.capWarn(kzt(cs.cap))}</p>}
          {d?.retirement.sex_assumed && <p className="text-xs text-steel">{p.sexNote(d.retirement.retire_age)}</p>}
          {d?.investment_decision === "PAYOUT" && (
            <div role="status" className="rounded-ui border border-l-4 border-line border-l-warn bg-card p-5">
              <div className="mb-2"><Badge tone="warn">{p.payoutTitle}</Badge></div>
              <p className="text-[15px] text-ink">{p.payoutText(d.retirement.retire_age)}</p>
            </div>)}
          {d?.investment_decision === "DATA_MISSING" && (
            <div role="status" className="rounded-ui border border-l-4 border-line border-l-warn bg-card p-5">
              <div className="mb-2"><Badge tone="warn">{p.noDataTitle}</Badge></div>
              <p className="text-[15px] text-ink">{p.noDataText}</p>
            </div>)}
          <Fold summary={p.currentTitle}>
            <div className="flex flex-col gap-3">
              <p className="text-sm text-steel">{p.currentLead}</p>
              <label className="flex items-center gap-2 text-sm text-ink">
                <input type="checkbox" checked={useCurrent} onChange={(e) => setUseCurrent(e.target.checked)} />{p.currentUse}
              </label>
              {useCurrent && <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-5">
                {(d?.funds ?? ["NBRK", "HF", "CENTRAS", "BCC", "ALATAU"]).map((k) => (
                  <NumberField key={k} label={names[k] ?? k} suffix="%" value={current[k] ?? 0} min={0} max={100}
                    onChange={(v) => Number.isFinite(v) && v >= 0 && setCurrent({ ...current, [k]: v })} />))}
              </div>}
              {useCurrent && q.error instanceof Refused && q.error.code === "current_weights" && <FieldError>{p.currentErr}</FieldError>}
            </div>
          </Fold>
          <p className="text-xs text-steel">{p.byInput}</p>
          {ready && err}
          <div className="flex flex-wrap justify-between gap-3 border-t border-line pt-4">
            <a className={secondary} href="#/strategy">{p.compareSelf}</a>
            <button type="button" className={primary} disabled={!d || stop} onClick={() => go(2)}>{p.next}</button>
          </div>
        </Card>
      </div>

      {/* ------------------------------------------------------------ 2 · preferences */}
      {step >= 2 && d && rp && !stop && (
        <div ref={refs[1]} className="scroll-mt-24">
          <Card className="flex flex-col gap-6">
            <StepTitle n="2" title={p.p2Title} />
            {p.rtQs.map((x, i) => (
              <Question key={i} q={x.q} answers={x.a} value={answers[i]}
                onChange={(v) => setAnswers(answers.map((a, j) => (j === i ? v : a)))} />))}
            <div className="flex flex-col gap-2">
              <h3 className="text-[17px] font-medium text-ink">{p.lossQ}</h3>
              <p className="text-[15px] leading-relaxed text-ink-2">{p.lossLead}</p>
              <LossPicker value={limit} onChange={setLimit} examples={d.limit_examples} amount={choices.amount} />
              {limit === 0 && <p className="text-sm text-steel">{p.lossZeroNote}</p>}
            </div>
            <div className="flex flex-col gap-3">
              <h3 className="text-[17px] font-medium text-ink">{p.nbrkQ}</h3>
              <div className="flex flex-wrap items-end gap-4">
                <Segmented label={p.nbrkQ} value={nbrkMode}
                  options={[{ value: "auto", label: p.nbrkAuto }, { value: "manual", label: p.nbrkManual }]}
                  onChange={setNbrkMode} />
                {nbrkMode === "manual" && <div className="w-40"><SelectField label={p.nbrkShare} value={String(nbrk)}
                  onChange={(v) => setNbrk(Number(v))} options={PRESETS.map((x) => ({ value: String(x), label: share(x) }))} /></div>}
              </div>
              <p className="text-sm text-steel">{nbrkMode === "auto" ? p.nbrkAutoNote : p.nbrkManualNote}</p>
            </div>
            {rp.hcr != null && rp.saved_share != null && <CapitalBar hcr={rp.hcr} saved={rp.saved_share} />}
            <div className="flex flex-col gap-1 rounded-ui bg-subtle px-4 py-3">
              <h3 className="text-[15px] font-semibold text-ink">{p.sTitle}</h3>
              {rp.s == null ? <p className="text-sm text-steel">{p.rtNeed}</p> : <>
                <p className="num text-[15px] text-ink">{p.sValue(num(rp.s, 2))}</p>
                <p className="text-sm text-ink-2">{rp.limited_by.map((k) => p.sLimited[k]).join("; ")}</p>
                <p className="text-xs text-steel">{p.sNote}</p>
              </>}
            </div>
            <Fold summary={p.advProfile}>
              <div className="flex flex-col gap-4">
                <Table head={["", ""]} align={["l", "r"]} rows={[
                  [p.pvcLabel, kzt(rp.pv_c)], [p.hcrLabel, num(rp.hcr, 3)], [p.rcLabel, num(rp.rc, 3)],
                  [p.rtLabel, num(rp.rt, 2)], [p.glideLabel, num(rp.glide, 3)]]} />
                <Table head={p.glideHead} align={["l", "r"]} rows={d.glide_nodes.map(([h, c], i) =>
                  [i === 0 ? `≤ ${h}` : i === d.glide_nodes.length - 1 ? `≥ ${h}` : String(h), num(c, 2)])} />
                <p className="text-sm text-steel">{p.glideNote}</p>
                {d.target_volatility && <p className="num text-sm text-ink-2"><b className="font-medium text-ink">{p.scaleTitle}: </b>
                  {p.scaleRow(pct(d.target_volatility.sigma_min, 2), pct(d.target_volatility.sigma_target, 2),
                    pct(d.target_volatility.sigma_maxret, 2))}</p>}
                <p className="text-sm text-ink-2">{p.capNote(pct(d.private_cap, 0))}</p>
                {excluded.length > 0 && <p className="text-sm text-steel">{p.closed(excluded.map((x) => names[x.key] ?? x.key).join(", "))}</p>}
              </div>
            </Fold>
            <div className="flex flex-wrap justify-between gap-3 border-t border-line pt-4">
              <button type="button" className={secondary} onClick={() => go(1)}>{p.editProfile}</button>
              <button type="button" className={primary} disabled={!answered || !d.investment_decision} onClick={() => go(3)}>{p.showPortfolio}</button>
            </div>
          </Card>
        </div>)}

      {/* ------------------------------------------------------------ 3 · portfolio */}
      {step >= 3 && d && d.investment_decision && !stop && (
        <div ref={refs[2]} className="scroll-mt-24 flex flex-col gap-4">
          <StepTitle n="3" title={p.p3Title} />
          <Fade busy={q.loading} className="flex flex-col gap-4">
            <Hero d={d} />
            {d.history && <WindowNote d={{ history: d.history }} />}
            {d.weights && d.amounts && <Weights d={d} amount={choices.amount} />}
            {d.rebalance && d.investment_decision !== "KEEP_ENPF" && d.rebalance.turnover > 0 &&
              <p className="text-sm text-ink-2">{p.moveLine(pct(d.rebalance.turnover, 1), kzt(d.rebalance.amount))}</p>}
            <Comparison d={d} />
            {cs && <Card><p className="text-[15px] leading-relaxed text-ink-2">{p.assumption(kzt(cs.monthly))}</p></Card>}
            <p className="text-xs text-steel">{p.byInput}</p>
            <div className="flex flex-wrap gap-3">
              <button type="button" className={secondary} onClick={() => go(1)}>{p.editProfile}</button>
              <a className={secondary} href="#/strategy">{p.compareSelf}</a>
            </div>
            <Advanced summary={p.advanced}>
              <Details d={d} />
            </Advanced>
          </Fade>
        </div>)}
      {ready && !d && !q.error && <Loading rows={2} />}
    </div>
  );
}

/** Everything for specialists: stresses, filters PASS/FAIL, recovery, schedule, versions. */
function Details({ d }: { d: R }) {
  const p = useT().ps;
  const names = useNames();
  const nb = d.nbrk_check!;
  const rec = d.investment_decision === "KEEP_ENPF" ? nb : d.selected;
  const filterRow = (k: typeof FILTERS[number]) => [p.filterNames[k],
    <Verdict key="r" f={d.investment_decision === "KEEP_ENPF" ? nb.filters : d.filter_results} k={k} />,
    <Verdict key="n" f={nb.filters} k={k} />, <Verdict key="x" f={d.no_filter?.filters} k={k} />];
  const recRow = (name: string, r: FilterRows["recovery"] | undefined) => r ? [name,
    r.start ? `${month(r.start)} – ${month(r.end)} (${p.months(r.months)})` : "—", p.months(r.completed),
    p.months(r.current), pct(r.depth, 2), r.pass ? <Badge key="b" tone="good">{p.pass}</Badge> : <Badge key="b" tone="bad">{p.fail}</Badge>] : null;
  return <>
    <Card className="flex flex-col gap-3">
      <h3 className="text-[17px] font-medium text-ink">{p.stressTitle}</h3>
      <Table head={p.stressHead} align={["l", "r", "r"]} rows={STRESSES.map((k, i) => [p.stressNames[i],
        rec ? pct(rec.stresses[k], 2) : "—", pct(nb.stresses[k], 2)])} />
      {rec && <p className="text-sm text-ink-2">{p.worstLine(pct(rec.worst, 2), kzt(rec.loss))}</p>}
      {d.fx_stress && <p className="text-sm text-steel">{p.fxLine(pct(d.fx_stress.shock, 2), month(d.fx_stress.start), month(d.fx_stress.end))}</p>}
    </Card>
    <Card className="flex flex-col gap-3">
      <h3 className="text-[17px] font-medium text-ink">{p.filtersTitle}</h3>
      <Table head={p.filtersHead} align={["l", "r", "r", "r"]} rows={FILTERS.map(filterRow)} />
      {d.real_filter_applied === false && <p className="text-sm text-steel">{p.realNotApplied}</p>}
      {d.filter_counts && d.candidates != null && <p className="text-sm text-steel">{p.counts(d.candidates, d.filter_counts.all)}</p>}
    </Card>
    {d.months_available != null && <Card className="flex flex-col gap-3">
      <h3 className="text-[17px] font-medium text-ink">{p.recoveryTitle}</h3>
      <p className="text-sm text-steel">{p.recoveryLead(num(d.months_available, 1))}</p>
      <Table head={p.recoveryHead} align={["l", "l", "r", "r", "r", "r"]} rows={[
        recRow(p.cmpChosen, (d.investment_decision === "KEEP_ENPF" ? nb.filters : d.filter_results)?.recovery),
        recRow(p.cmpNbk, nb.filters.recovery),
        ...(d.recovery_results?.funds ?? []).filter((f) => f.key !== "NBRK")
          .map((f) => recRow(names[f.key] ?? f.key, f)),
      ].filter((r): r is NonNullable<typeof r> => r != null)} />
      <p className="text-xs text-steel">{p.fundsInfo}</p>
    </Card>}
    <Card className="flex flex-col gap-2">
      <h3 className="text-[17px] font-medium text-ink">{p.scheduleTitle}</h3>
      {d.schedule && <p className="text-sm text-ink-2">{p.nextReview(month(d.schedule.next_review))}</p>}
      {d.schedule?.next_glide_node && <p className="text-sm text-ink-2">{p.nextNode(d.schedule.next_glide_node.years,
        d.schedule.next_glide_node.in_years, num(d.schedule.next_glide_node.c, 2))}</p>}
      {d.history && <p className="text-xs text-steel">{p.versions(d.model_version, month(d.data_version?.returns_to),
        month(d.history.start), month(d.history.end))}</p>}
    </Card>
  </>;
}

