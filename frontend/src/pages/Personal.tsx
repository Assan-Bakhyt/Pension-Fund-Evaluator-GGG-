// "My strategy" (Personalized Strategy, queue 1 of the brief, DECISIONS #58, #60, #65): a quiz with one question per
// screen (docs/Quiz.dc.html), then the result (docs/Personal.dc.html). Every number comes from POST /api/advisor with
// objective "personal" (pfe.core.profile); this file only renders, formats and hides funds with a 0% share.
// The profile and the answers live in the shared session state (state.tsx), never stored.
import { useEffect, useRef, useState, type ReactNode } from "react";
import { api, DataMissing, Refused, type FilterRows, type Personal as R, type PersonalPortfolio } from "../api";
import { Advanced, Arrowed, Badge, btn, Card, Disclaimer, ErrorBox, FieldError, Fade, Fold, HelpTip, Loading, NumberField,
  Segmented, SelectField, Table } from "../components/ui";
import { kzt, month, num, pct, riskLevel, share, swingLevel } from "../format";
import { useNames, useT } from "../i18n";
import { useAsync, useChoices, useDebounced, usePersonalRequest } from "../state";
import { DataMissingBox, WindowNote } from "./Advisor";
import { FundList } from "../components/funds";

const SCORES = [0, 0.5, 1];
const PRESETS = Array.from({ length: 21 }, (_, i) => i * 5);
const FILTERS = ["real_floor", "loss_limit", "recovery"] as const;
const STRESSES = ["private_down", "nbrk_down", "market_crisis", "fx_down"];
const STEPS = 7;

/** A big answer card with a radio dot (the quiz's choice style). */
function Choice({ on, onPick, label, sub }: { on: boolean; onPick: () => void; label: string; sub: string }) {
  return (
    <button type="button" role="radio" aria-checked={on} onClick={onPick}
      className={`lift-sm flex items-center gap-4 rounded-[18px] border-[1.5px] px-5 py-4 text-left
        ${on ? "border-ink bg-lime-soft" : "border-line bg-card hover:border-steel"}`}>
      <span aria-hidden="true" className={`h-[22px] w-[22px] shrink-0 rounded-full bg-card transition-[border-width,border-color] duration-200 ${on ? "pop border-[7px] border-ink" : "border-2 border-fog"}`} />
      <span className="flex flex-col gap-1">
        <b className="text-[17px] text-ink">{label}</b>
        <span className="text-[14px] leading-[1.45] text-ink-2">{sub}</span>
      </span>
    </button>);
}

/** A pill button of a small choice (sex). */
function Pill({ on, onPick, children }: { on: boolean; onPick: () => void; children: ReactNode }) {
  return (
    <button type="button" aria-pressed={on} onClick={onPick}
      className={`lift-sm min-h-12 rounded-[14px] border-[1.5px] px-5 text-[16px] font-semibold
        ${on ? "border-navy bg-navy text-navy-fg" : "border-line bg-card text-ink hover:border-steel"}`}>{children}</button>);
}

/** One of the three tiles next to the split: average a year / beat inflation / how much it jumps. */
function ResultTiles({ x }: { x: PersonalPortfolio }) {
  const d = useT().ds;
  const level = swingLevel(x.volatility);
  return (
    <div className="flex flex-col gap-3">
      <div className="lift-sm rounded-[18px] bg-lime-soft px-5 py-4">
        <div className="flex items-center gap-1.5 text-[13px] text-lime-soft-ink">{d.avgYear}<HelpTip>{d.avgTip}</HelpTip></div>
        <div className="num display mt-1 text-[38px] leading-none text-lime-ink dark:text-lime">{pct(x.expected_return, 1)}</div>
      </div>
      <div className="lift-sm rounded-[18px] bg-subtle px-5 py-4">
        <div className="flex items-center gap-1.5 text-[13px] text-ink-2">{x.real_hist >= 0 ? d.beatInfl : d.lostInfl}<HelpTip>{d.realTip}</HelpTip></div>
        <div className={`num mt-1 text-[24px] font-bold ${x.real_hist >= 0 ? "text-ink" : "text-bad"}`}>{pct(x.real_hist, 1, true)}</div>
      </div>
      <div className="lift-sm rounded-[18px] bg-subtle px-5 py-4">
        <div className="flex items-center gap-1.5 text-[13px] text-ink-2">{d.swing}<HelpTip>{d.swingTip(pct(x.volatility, 1))}</HelpTip></div>
        <div className="mt-1 text-[24px] font-bold text-ink">{level ? d.swingLevels[level] : "—"}</div>
      </div>
    </div>);
}

const STATUS_TONE: Record<string, string> = {
  TRANSFER: "bg-lime-soft text-lime-soft-ink",
  TRANSFER_CAUTION: "bg-note text-note-ink",
  KEEP_ENPF: "bg-subtle text-ink",
  INFEASIBLE: "bg-bad/10 text-bad",
};

/** The quiz: one question per screen, progress bar, back / next; a live summary on the right. */
function Quiz({ r, loading, onDone, step, setStep }: { r: R | undefined; loading: boolean; onDone: () => void;
  step: number; setStep: (n: number) => void }) {
  const { meta, choices: c, set } = useChoices();
  const t = useT();
  const d = t.ds, p = t.ps;
  const names = useNames();
  const [rawAge, setRawAge] = useState(c.age == null ? "" : String(c.age));
  const n = Number(rawAge);
  const ageOk = rawAge !== "" && Number.isInteger(n) && n >= 18 && n <= 100;
  const typed = c.incomeMode === "salary" ? c.salary : c.opv;
  const cs = r?.contribution_summary;
  const rp = r?.risk_profile;
  const payout = r?.investment_decision === "PAYOUT";
  const nothing = r?.investment_decision === "DATA_MISSING";
  const examples = r?.limit_examples ?? [];
  const after10 = examples.find((e) => e.limit === 10)?.after;
  const answered = c.rtAnswers.every((a) => a != null);
  const valid = [ageOk && !!r && !payout, !nothing, !c.employed || typed > 0, c.rtAnswers[0] != null,
    c.rtAnswers[1] != null, c.rtAnswers[2] != null, answered][step];
  const rt = (i: number, v: number) => set({ rtAnswers: c.rtAnswers.map((a, j) => (j === i ? v : a)) });
  const q = [d.qAge, d.qSaved, d.qOpv, d.qFall(kzt(c.amount), after10 != null ? kzt(after10) : "—"), d.qGoal, d.qExp, d.qLoss][step];
  const head = useRef<HTMLHeadingElement>(null);
  // Motion: the next question slides in from the right, the previous one from the left
  const prev = useRef(step);
  const dir = step >= prev.current ? "q-next" : "q-back";
  useEffect(() => { head.current?.focus({ preventScroll: true }); prev.current = step; }, [step]);

  return (
    <div className="flex flex-wrap items-start gap-7">
      <section className="flex min-w-0 flex-[999_1_540px] flex-col gap-6 rounded-[28px] border border-line bg-card p-6 shadow-soft sm:p-10">
        <div className="flex flex-col gap-2.5">
          <div className="flex justify-between gap-3 text-[14px] font-semibold text-ink-2">
            <span>{d.qOf(step + 1, STEPS)}</span><span>{step < 3 ? d.secAbout : d.secRisk}</span></div>
          <div className="h-2 overflow-hidden rounded-full bg-subtle" role="progressbar" aria-valuemin={1} aria-valuemax={STEPS} aria-valuenow={step + 1}>
            <div className="h-full rounded-full bg-good transition-all duration-500 ease-out" style={{ width: `${((step + 1) / STEPS) * 100}%` }} /></div>
        </div>
        <div key={step} className={`flex flex-col gap-6 ${dir}`}>
        <div className="flex flex-col gap-2.5">
          <h1 ref={head} tabIndex={-1} className="display text-[30px] leading-[1.1] outline-none sm:text-[38px]">{q.title}</h1>
          <p className="text-[17px] leading-[1.55] text-ink-2">{q.hint}</p>
        </div>

        {step === 0 && (
          <div className="flex flex-col gap-5">
            <div className="flex flex-col gap-2">
              <label htmlFor="quiz-age" className="text-[14px] text-ink-2">{d.ageLabel}</label>
              <input id="quiz-age" type="number" inputMode="numeric" min={18} max={100} value={rawAge} placeholder="18–100"
                aria-invalid={rawAge !== "" && !ageOk}
                onChange={(e) => {
                  setRawAge(e.target.value);
                  const v = Number(e.target.value);
                  set({ age: e.target.value !== "" && Number.isInteger(v) && v >= 18 && v <= 100 ? v : null });
                }}
                className={`num min-h-16 rounded-[14px] bg-card px-5 text-[28px] font-bold text-ink ${rawAge !== "" && !ageOk ? "border-2 border-bad" : "border border-line"}`} />
              {rawAge !== "" && !ageOk && <FieldError>{p.ageErr}</FieldError>}
            </div>
            <div className="flex flex-col gap-2 text-[14px] text-ink-2">
              <span>{d.sexLabel} <span className="text-[13px]">{d.sexNote}</span></span>
              <div className="flex flex-wrap gap-2">
                {(["male", "female", "unspecified"] as const).map((s) => (
                  <Pill key={s} on={c.sex === s} onPick={() => set({ sex: s })}>{s === "male" ? d.male : s === "female" ? d.female : d.sexNone}</Pill>))}
              </div>
              {r?.retirement.sex_assumed && <span className="text-[13px] text-steel">{p.sexNote(r.retirement.retire_age)}</span>}
            </div>
            {payout && <div role="status" className="rounded-[16px] bg-note px-5 py-4 text-[15px] text-note-ink">
              <b>{p.payoutTitle}. </b>{p.payoutText(r!.retirement.retire_age)}</div>}
          </div>)}

        {step === 1 && (
          <div className="flex flex-col gap-4">
            <NumberField big money label={d.savedLabel} value={c.amount} onChange={(v) => Number.isFinite(v) && v >= 0 && set({ amount: v })} />
            <div className="rounded-[16px] bg-subtle px-5 py-4 text-[15px] leading-[1.55] text-ink-2"><b className="text-ink">{d.whereTitle}</b> {d.whereText}</div>
            {nothing && <div role="status" className="rounded-[16px] bg-note px-5 py-4 text-[15px] text-note-ink">{p.noDataText}</div>}
          </div>)}

        {step === 2 && (
          <div className="flex flex-col gap-4">
            {c.employed && <>
              <Segmented label={d.qOpv.title} value={c.incomeMode}
                options={[{ value: "salary", label: d.modeSalary }, { value: "opv", label: d.modeOpv }]}
                onChange={(v) => set({ incomeMode: v })} />
              {c.incomeMode === "salary"
                ? <NumberField big money label={d.salaryLabel} value={c.salary} error={c.salary > 0 ? null : p.needContribution}
                    onChange={(v) => set({ salary: v })} />
                : <NumberField big money label={d.opvLabel} value={c.opv} error={c.opv > 0 ? null : p.needContribution}
                    onChange={(v) => set({ opv: v })} />}
              {cs && c.incomeMode === "salary" && cs.employed && (
                <div className="rounded-[16px] bg-lime-soft px-5 py-4 text-[16px] text-lime-soft-ink">
                  {d.opvCalc(pct(meta.opv_rule.rate, 0), kzt(cs.typed), kzt(cs.monthly))}</div>)}
              {cs?.capped && cs.cap != null && <p className="text-[14px] text-warn">{d.opvCapped(kzt(cs.cap))}</p>}
            </>}
            <label className="flex items-center gap-3 text-[15px] text-ink-2">
              <input type="checkbox" className="h-5 w-5" checked={!c.employed} onChange={(e) => set({ employed: !e.target.checked })} />
              {d.notWorking}</label>
            {!c.employed && <p className="text-[14px] text-steel">{d.notWorkingNote}</p>}
            <p className="text-[13px] text-steel">{p.byInput}</p>
          </div>)}

        {step >= 3 && step <= 5 && (
          <div role="radiogroup" aria-label={q.title} className="flex flex-col gap-3">
            {d.rtOpts[step - 3].map(([label, sub], i) => (
              <Choice key={i} on={c.rtAnswers[step - 3] === SCORES[i]} onPick={() => rt(step - 3, SCORES[i])} label={label} sub={sub} />))}
          </div>)}

        {step === 6 && (
          <div className="flex flex-col gap-4">
            <div role="radiogroup" aria-label={q.title} className="flex flex-col gap-3">
              {examples.map((e) => {
                const [label, sub] = e.limit === 0 ? d.lossZero(kzt(c.amount)) : d.lossUpTo(e.limit, kzt(e.after));
                return <Choice key={e.limit} on={c.lossLimit === e.limit} onPick={() => set({ lossLimit: e.limit })} label={label} sub={sub} />;
              })}
              <Choice on={c.lossLimit == null} onPick={() => set({ lossLimit: null })} label={d.lossUnknown[0]} sub={d.lossUnknown[1]} />
            </div>
            {c.lossLimit === 0 && <p className="text-[14px] text-steel">{d.lossZeroNote}</p>}
            <Fold summary={d.extraTitle}>
              <div className="flex flex-col gap-4">
                <div className="flex flex-wrap items-end gap-4">
                  <Segmented label={p.nbrkQ} value={c.nbrkMode}
                    options={[{ value: "auto", label: p.nbrkAuto }, { value: "manual", label: p.nbrkManual }]}
                    onChange={(v) => set({ nbrkMode: v })} />
                  {c.nbrkMode === "manual" && <div className="w-40"><SelectField label={p.nbrkShare} value={String(c.nbrkShare)}
                    onChange={(v) => set({ nbrkShare: Number(v) })} options={PRESETS.map((x) => ({ value: String(x), label: share(x) }))} /></div>}
                </div>
                <p className="text-sm text-steel">{c.nbrkMode === "auto" ? p.nbrkAutoNote : p.nbrkManualNote}</p>
                <div className="border-t border-line pt-3">
                  <p className="text-sm font-semibold text-ink">{p.currentTitle}</p>
                  <p className="mt-1 text-sm text-steel">{p.currentLead}</p>
                  <label className="mt-2 flex items-center gap-2 text-sm text-ink">
                    <input type="checkbox" checked={c.useCurrent} onChange={(e) => set({ useCurrent: e.target.checked })} />{p.currentUse}</label>
                  {c.useCurrent && <div className="mt-3 grid gap-3 sm:grid-cols-3 lg:grid-cols-5">
                    {(r?.funds ?? ["NBRK", "HF", "CENTRAS", "BCC", "ALATAU"]).map((k) => (
                      <NumberField key={k} label={names[k] ?? k} suffix="%" value={c.currentWeights[k] ?? 0} min={0} max={100}
                        onChange={(v) => Number.isFinite(v) && v >= 0 && set({ currentWeights: { ...c.currentWeights, [k]: v } })} />))}
                  </div>}
                </div>
              </div>
            </Fold>
          </div>)}

        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-5">
          <button type="button" className={btn.ghost} disabled={step === 0} onClick={() => setStep(step - 1)}><Arrowed>{d.back}</Arrowed></button>
          {step < STEPS - 1
            ? <button type="button" className={btn.dark} disabled={!valid || (step === 0 && loading && !r)} onClick={() => setStep(step + 1)}>{d.next}</button>
            : <button type="button" className={btn.cta} disabled={!valid || !r?.investment_decision} onClick={onDone}><Arrowed>{d.showResult}</Arrowed></button>}
        </div>
      </section>

      <aside className="flex min-w-0 flex-[1_1_280px] flex-col gap-4">
        <div className="flex flex-col gap-3.5 rounded-[22px] border border-line bg-card p-6">
          <b className="text-[16px] text-ink">{d.sideKnow}</b>
          <Row k={d.sideAge} v={c.age != null ? String(c.age) : "—"} />
          <Row k={d.sideYears} v={rp && !payout ? p.yearsVal(rp.years) : "—"} />
          <Row k={d.sideSaved} v={kzt(c.amount)} />
          <Row k={d.sideOpv} v={cs ? kzt(cs.monthly) : "—"} />
        </div>
        <div className="flex flex-col gap-2 rounded-[22px] bg-hero p-6 text-hero-fg">
          <b className="text-lime">{d.sideNoRightTitle}</b>
          <span className="text-[15px] leading-[1.55] text-hero-muted">{d.sideNoRight}</span>
        </div>
        <div className="flex items-start gap-2.5 px-1.5 text-[13px] leading-[1.5] text-ink-2">
          <svg className="shrink-0" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
            <rect x="5" y="11" width="14" height="9" rx="2" /><path d="M8 11V8a4 4 0 0 1 8 0v3" /></svg>
          {d.sidePrivacy}
        </div>
      </aside>
    </div>);
}

function Row({ k, v }: { k: string; v: string }) {
  return <div className="flex justify-between gap-3 text-[15px]"><span className="text-ink-2">{k}</span><b className="num text-ink">{v}</b></div>;
}

/** The result screen (docs/Personal.dc.html): stepper and profile chips, the main card, "if nothing changes" vs
 * "our variant", why, the disclaimer, what to do next, a way to "Choose yourself", and "For specialists". */
function Result({ r, busy, onEdit }: { r: R; busy: boolean; onEdit: () => void }) {
  const { choices: c } = useChoices();
  const t = useT();
  const d = t.ds, p = t.ps;
  const names = useNames();
  const decision = r.investment_decision!;
  const rp = r.risk_profile;
  const nb = r.nbrk_check!;
  const keep = decision === "KEEP_ENPF";
  const none = decision === "INFEASIBLE";
  const x = keep ? nb : r.selected ?? null;
  const w = r.weights ?? null;
  const held = w ? w.map((v, i) => ({ k: r.funds[i], v })).filter((h) => h.v > 0) : [];
  const privateHeld = held.filter((h) => h.k !== "NBRK");
  const headline = keep ? d.headlineKeep : none ? d.headlineNone
    : d.headline(privateHeld.length, held.some((h) => h.k === "NBRK"));
  const reasons = (r.decision_reasons ?? []).map((code) => {
    const [k, detail] = code.split(":");
    if (keep) return p.keepText[k] ?? k;
    if (none) return null;
    return d.plainReason(k, k === "nbrk_failed" ? detail ?? null : null);
  }).filter(Boolean) as string[];
  const why = none ? r.breach.map((b) => p.breach[b] ?? b).join("; ") : "";
  const level = riskLevel(rp.s);
  const lw = level ? d.levelWords[level] : "";
  const limit = rp.limited_by.includes("rt") ? "rt" : rp.limited_by[0] ?? "rt";
  const limitText = d.whyLimit[limit](lw);
  const cs = r.contribution_summary;
  const realLine = (v: number) => (v >= 0 ? d.beatLine(pct(v, 1, true)) : d.lostLine(pct(v, 1, true)));

  return (
    <Fade busy={busy} className="stagger flex flex-col gap-6">
      {/* stepper + profile chips */}
      <div className="no-print flex flex-col gap-4">
        <ol className="flex flex-wrap gap-2.5">
          {d.stepper.map((s, i) => (
            <li key={s} className={`inline-flex items-center gap-2 rounded-full px-3.5 py-2 text-[14px] font-semibold
              ${i === 2 ? "bg-navy text-navy-fg dark:bg-hero dark:text-hero-fg" : "border border-line bg-card text-ink"}`}>
              <span className={`grid h-6 w-6 place-items-center rounded-full text-[12px] ${i === 2 ? "bg-lime text-lime-ink" : "bg-good text-white"}`}>
                {i === 2 ? "3" : <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3.5" strokeLinecap="round" aria-hidden="true"><path d="M5 12l5 5 9-10" /></svg>}
              </span>{s}
            </li>))}
        </ol>
        <div className="flex flex-wrap items-center gap-2 text-[14px] text-ink-2">
          {[d.chipAge(c.age ?? 0, p.yearsVal(rp.years)), d.chipSaved(kzt(c.amount)), d.chipOpv(kzt(cs.monthly)),
            r.limit == null ? d.chipLossNone : d.chipLoss(r.limit)].map((s) => (
            <span key={s} className="num rounded-full border border-line bg-card px-3.5 py-1.5">{s}</span>))}
          <button type="button" onClick={onEdit} className="px-1 text-[14px] font-semibold text-ink underline underline-offset-2">{d.editAnswers}</button>
        </div>
      </div>

      {/* main card */}
      <section className="print-break flex flex-col gap-6 rounded-[28px] border border-line bg-card p-6 shadow-soft sm:p-9">
        <div className="flex items-center gap-2">
          <span className={`rounded-full px-3 py-1 text-[13px] font-semibold ${STATUS_TONE[decision] ?? "bg-subtle text-ink"}`}>{d.status[decision]}</span>
          <HelpTip>{d.statusTip[decision]}</HelpTip>
        </div>
        <h1 className="display text-[30px] leading-[1.08] sm:text-[44px]">{headline}</h1>
        {(reasons.length > 0 || none) && (
          <div className="flex flex-col gap-1.5 text-[16px] leading-[1.55] text-ink-2">
            {none && <p>{p.infeasibleText(why)}</p>}
            {reasons.map((s) => <p key={s}>{s}</p>)}
            {keep && <p>{r.rebalance == null ? p.keepUnknown : r.rebalance.turnover < 1e-9 ? p.keepHeld : p.keepMove(kzt(r.rebalance.amount))}</p>}
          </div>)}
        {x && w && r.amounts && (
          <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_280px]">
            <div className="flex flex-col gap-3">
              <FundList funds={r.funds} weights={w} amounts={r.amounts} />
              {!keep && r.rebalance && r.rebalance.turnover > 0 &&
                <p className="text-[14px] text-ink-2">{p.moveLine(pct(r.rebalance.turnover, 1), kzt(r.rebalance.amount))}</p>}
            </div>
            <ResultTiles x={x} />
          </div>)}
      </section>

      {/* if nothing changes vs our variant */}
      {!keep && (
        <div className="grid gap-4 md:grid-cols-2">
          <div className="lift-card flex flex-col gap-1.5 rounded-[22px] border border-line bg-card p-6">
            <span className="text-[13px] font-semibold tracking-[0.05em] text-ink-2 uppercase">{d.ifNothing}</span>
            <b className="text-[22px] text-ink">{d.allNbk}</b>
            <span className="text-[16px] text-ink-2">{d.avgLine(pct(nb.expected_return, 1))}</span>
            <span className={`text-[16px] font-semibold ${nb.real_hist >= 0 ? "text-good" : "text-bad"}`}>{realLine(nb.real_hist)}</span>
          </div>
          {x && !none ? (
            <div className="lift-card flex flex-col gap-1.5 rounded-[22px] bg-hero p-6 text-hero-fg">
              <span className="text-[13px] font-semibold tracking-[0.05em] text-lime uppercase">{d.ours}</span>
              <b className="text-[22px]">{held.map((h) => names[h.k] ?? h.k).join(" · ")}</b>
              <span className="text-[16px] text-hero-muted">{d.avgLine(pct(x.expected_return, 1))}</span>
              <span className={`text-[16px] font-semibold ${x.real_hist >= 0 ? "text-lime" : "text-[#ff9b93]"}`}>{realLine(x.real_hist)}</span>
            </div>
          ) : <div className="flex flex-col justify-center gap-1.5 rounded-[22px] bg-hero p-6 text-hero-fg">
              <span className="text-[13px] font-semibold tracking-[0.05em] text-lime uppercase">{d.ours}</span>
              <b className="text-[20px]">{d.headlineNone}</b></div>}
        </div>)}

      {/* why */}
      {rp.s != null && (
        <section className="print-break flex flex-col gap-5 rounded-[22px] border border-line bg-card p-6 sm:p-7">
          <h2 className="text-[22px] font-bold">{d.whyTitle}</h2>
          <div className="grid gap-5 md:grid-cols-3">
            <div><b className="text-[16px] text-ink">{d.whyYears(p.yearsVal(rp.years))}</b>
              <p className="mt-1 text-[15px] leading-[1.55] text-ink-2">{rp.years >= 10 ? d.whyYearsLong : d.whyYearsShort}</p></div>
            {rp.hcr != null && <div><b className="text-[16px] text-ink">{d.whyAhead(pct(rp.hcr, 0))}</b>
              <p className="mt-1 text-[15px] leading-[1.55] text-ink-2">{rp.hcr >= 0.5 ? d.whyAheadHigh : d.whyAheadLow}</p></div>}
            <div><b className="text-[16px] text-ink">{limitText.t}</b>
              <p className="mt-1 text-[15px] leading-[1.55] text-ink-2">{limitText.d}</p></div>
          </div>
          <div className="flex flex-col gap-2">
            <div className="flex justify-between gap-3 text-[13px] text-ink-2">
              <span>{d.scaleCalm}</span><b className="text-ink">{d.scaleYou(lw)}</b><span>{d.scaleTop}</span></div>
            <div className="relative h-2.5 rounded-full bg-gradient-to-r from-[#cfe8f3] to-lime" aria-hidden="true">
              <span className="travel absolute top-1/2 h-5 w-5 -translate-x-1/2 -translate-y-1/2 rounded-full border-[3px] border-card bg-navy shadow"
                style={{ left: `${rp.s * 100}%` }} />
            </div>
          </div>
          <p className="text-[13px] leading-[1.5] text-steel">{p.assumption(kzt(cs.monthly))} {p.byInput}</p>
        </section>)}

      <Disclaimer />

      {/* what to do next */}
      <section className="print-break flex flex-col gap-5 rounded-[22px] border border-line bg-card p-6 sm:p-7">
        <h2 className="text-[22px] font-bold">{keep || none ? d.keepTitle : d.nextTitle}</h2>
        {keep || none ? (
          <p className="text-[15px] leading-[1.55] text-ink-2">{keep ? `${r.rebalance == null ? p.keepUnknown : r.rebalance.turnover < 1e-9 ? p.keepHeld : p.keepMove(kzt(r.rebalance.amount))} ${d.recalc}` : d.noneNext}</p>
        ) : (
          <ol className="grid gap-5 md:grid-cols-3">
            {d.nextSteps.map((s, i) => (
              <li key={s.t} className="flex gap-3">
                <span className="num grid h-8 w-8 shrink-0 place-items-center rounded-full bg-lime-soft text-[15px] font-bold text-lime-soft-ink">{i + 1}</span>
                <span><b className="text-[16px] text-ink">{s.t}</b><span className="mt-0.5 block text-[15px] leading-[1.5] text-ink-2">{s.d}</span></span>
              </li>))}
          </ol>)}
        <div className="no-print flex flex-wrap items-center gap-3">
          <button type="button" className={btn.outline} onClick={() => window.print()}>{d.pdf}</button>
          <span className="text-[13px] text-steel">{d.pdfNote} {d.timing}</span>
        </div>
      </section>

      <section className="no-print flex flex-col gap-3 rounded-[24px] bg-hero p-7 text-hero-fg">
        <h2 className="text-[22px] font-bold text-hero-fg">{d.notFitTitle}</h2>
        <p className="text-[16px] text-hero-muted">{d.notFitText}</p>
        <div><a href="#/strategy/compare" className={btn.cta}><Arrowed>{d.notFitCta}</Arrowed></a></div>
      </section>

      <Advanced summary={`${d.specialists} · ${d.specialistsLead}`}>
        <Specialists r={r} />
      </Advanced>
    </Fade>);
}

/** Everything that was on the screen before the redesign, for specialists: formulas, the risk profile, the
 * comparison table with PASS/FAIL, stresses, filters, recovery, schedule, windows. */
function Specialists({ r }: { r: R }) {
  const t = useT();
  const p = t.ps;
  const names = useNames();
  const rp = r.risk_profile;
  const tv = r.target_volatility;
  const mono = "rounded-[12px] bg-subtle px-4 py-3 font-mono text-[12px] leading-[1.6] text-ink-2";
  return <>
    <Card className="flex flex-col gap-4">
      <div className="grid gap-3 md:grid-cols-3">
        <code className={mono}>HCR = PV_C / (S + PV_C) = {num(rp.hcr, 3)}<br />PV_C = {kzt(rp.pv_c)}</code>
        <code className={mono}>s = min(RC; RT; c(H)) = {num(rp.s, 2)}<br />RC {num(rp.rc, 3)} · RT {num(rp.rt, 2)} · c(H) {num(rp.glide, 3)} · {rp.limited_by.join(", ")}</code>
        {tv && <code className={mono}>σ_target = σ_min + s·(σ_maxret − σ_min)<br />= {pct(tv.sigma_min, 2)} + {num(rp.s, 2)}·({pct(tv.sigma_maxret, 2)} − {pct(tv.sigma_min, 2)}) = {pct(tv.sigma_target, 2)}</code>}
      </div>
      {r.history && <WindowNote d={{ history: r.history }} />}
      <Table head={p.glideHead} align={["l", "r"]} rows={r.glide_nodes.map(([h, c], i) =>
        [i === 0 ? `≤ ${h}` : i === r.glide_nodes.length - 1 ? `≥ ${h}` : String(h), num(c, 2)])} />
      <p className="text-sm text-steel">{p.glideNote}</p>
      <p className="text-sm text-ink-2">{p.capNote(pct(r.private_cap, 0))}
        {(r.excluded ?? []).length > 0 && <> {p.closed((r.excluded ?? []).map((x) => names[x.key] ?? x.key).join(", "))}</>}</p>
    </Card>
    <Comparison d={r} />
    <Details d={r} />
  </>;
}

export default function Personal() {
  const { choices: c } = useChoices();
  const p = useT().ps;
  const answered = c.rtAnswers.every((a) => a != null);
  const [view, setView] = useState<"quiz" | "result">(answered ? "result" : "quiz");
  const [step, setStep] = useState(0);
  const body = usePersonalRequest();
  const key = useDebounced(JSON.stringify(body), 300);
  const q = useAsync(() => (key === "null" ? Promise.resolve(undefined) : api.personal(JSON.parse(key))), [key]);
  const r = body ? q.data : undefined;
  const top = useRef<HTMLDivElement>(null);
  const go = (v: "quiz" | "result", s = step) => {
    setView(v); setStep(s);
    requestAnimationFrame(() => top.current?.scrollIntoView({ behavior: "smooth", block: "start" }));
  };
  const missing = q.error instanceof DataMissing ? q.error : null;
  const err = missing ? <DataMissingBox e={missing} />
    : q.error instanceof Refused ? <FieldError>{p.refused} {q.error.message}</FieldError>
    : q.error ? <ErrorBox error={q.error} /> : null;
  const showResult = view === "result" && answered && r?.investment_decision
    && r.investment_decision !== "PAYOUT" && r.investment_decision !== "DATA_MISSING";
  useEffect(() => { if (view === "result" && body && !answered) setView("quiz"); }, [answered]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div ref={top} className="scroll-mt-24 flex flex-col gap-6">
      {err}
      {showResult ? <Result r={r!} busy={q.loading} onEdit={() => go("quiz", 0)} />
        : view === "result" && !r && !q.error ? <Loading rows={3} />
        : <Quiz r={r} loading={q.loading} step={step} setStep={(s) => go("quiz", s)} onDone={() => go("result")} />}
    </div>);
}

// ---------------------------------------------------------------------------------- specialists (unchanged tables)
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

