// Home page of the redesign (docs/Main.dc.html, DESIGN_SPEC §1). The quick estimate's numbers (years to
// retirement, share of the pension still ahead = HCR) come from POST /api/advisor (objective "personal", no risk
// answers yet); nothing is computed here. The profile typed here is the shared session profile (state.tsx).
import { useState } from "react";
import { api } from "../api";
import { Arrowed, btn, Disclaimer, NumberField } from "../components/ui";
import { month, pct } from "../format";
import { useT } from "../i18n";
import { useAsync, useChoices, useDebounced, usePersonalRequest } from "../state";

function Check({ children }: { children: string }) {
  return (
    <span className="inline-flex items-center gap-2">
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="var(--c-good)" strokeWidth="2.5" strokeLinecap="round" aria-hidden="true">
        <path d="M5 12l5 5 9-10" /></svg>{children}
    </span>);
}

function QuickEstimate() {
  const { meta, choices, set } = useChoices();
  const t = useT();
  const d = t.ds;
  const [rawAge, setRawAge] = useState(choices.age == null ? "" : String(choices.age));
  const n = Number(rawAge);
  const ageOk = rawAge !== "" && Number.isInteger(n) && n >= 18 && n <= 100;
  const body = usePersonalRequest(false);
  const key = useDebounced(JSON.stringify(body), 300);
  const q = useAsync(() => (key === "null" ? Promise.resolve(undefined) : api.personal(JSON.parse(key))), [key]);
  const r = body ? q.data : undefined;
  const rp = r?.risk_profile;
  const payout = r?.investment_decision === "PAYOUT";
  return (
    <div className="float-in flex w-full max-w-[480px] flex-col gap-4 rounded-[var(--radius-card)] border border-line bg-card p-6 shadow-lift sm:p-7">
      <div className="flex items-center justify-between gap-3">
        <span className="text-[17px] font-bold text-ink">{d.quickTitle}</span>
        <span className="rounded-full bg-subtle px-2.5 py-1 text-xs text-ink-2">{d.quickAsOf(month(meta.as_of))}</span>
      </div>
      <div className="flex flex-col gap-1.5">
        <label htmlFor="home-age" className="text-[13px] font-medium text-ink-2">{d.quickAge}</label>
        <input id="home-age" type="number" inputMode="numeric" min={18} max={100} value={rawAge} placeholder="18–100"
          aria-invalid={rawAge !== "" && !ageOk}
          onChange={(e) => {
            setRawAge(e.target.value);
            const v = Number(e.target.value);
            set({ age: e.target.value !== "" && Number.isInteger(v) && v >= 18 && v <= 100 ? v : null });
          }}
          className={`num min-h-16 rounded-[14px] bg-card px-4 text-[26px] font-bold text-ink ${rawAge !== "" && !ageOk ? "border-2 border-bad" : "border border-line"}`} />
        {rawAge !== "" && !ageOk && <span className="text-sm font-medium text-bad">{d.quickNeedAge}</span>}
      </div>
      <NumberField big money label={d.quickSaved} suffix="₸" value={choices.amount} help={d.quickSavedTip}
        onChange={(v) => Number.isFinite(v) && v >= 0 && set({ amount: v })} />
      <NumberField big money label={d.quickOpv} suffix="₸" value={choices.opv} help={d.quickOpvTip}
        onChange={(v) => set({ opv: v, incomeMode: "opv", employed: true })} />
      {payout ? (
        <div className="rounded-[16px] bg-note px-4 py-3 text-[14px] text-note-ink">{t.ps.payoutText(r!.retirement.retire_age)}</div>
      ) : (
        <div className={`flex flex-col gap-2.5 rounded-[16px] bg-lime-soft px-4 py-4 text-lime-soft-ink transition-opacity ${q.loading ? "opacity-60" : ""}`}>
          <div className="flex justify-between gap-3 text-[15px]"><span>{d.quickYears}</span>
            <b className="num text-ink dark:text-lime-soft-ink">{rp ? t.ps.yearsVal(rp.years) : "—"}</b></div>
          <div className="flex justify-between gap-3 text-[15px]"><span>{d.quickAhead}</span>
            <b className="num text-ink dark:text-lime-soft-ink">{rp?.hcr != null ? pct(rp.hcr, 0) : "—"}</b></div>
          <div className="flex h-2 overflow-hidden rounded-full bg-card" aria-hidden="true">
            <span className="rounded-full bg-good transition-[width] duration-700 ease-out" style={{ width: `${(rp?.hcr ?? 0) * 100}%` }} /></div>
          {rp?.hcr != null && <span className="text-xs">{rp.hcr >= 0.5 ? d.quickAheadNote(pct(rp.hcr, 0)) : d.quickAheadNoteLow(pct(rp.hcr, 0))}</span>}
        </div>)}
      <a href="#/strategy" className={btn.cta}><Arrowed>{d.quickCta}</Arrowed></a>
    </div>);
}

export default function Home() {
  const { meta } = useChoices();
  const d = useT().ds;
  return (
    <div className="flex flex-col">
      <section className="mx-auto flex w-full max-w-[1240px] flex-wrap items-center gap-12 px-4 pt-12 pb-16 sm:px-8 md:pt-16 lg:gap-14">
        <div className="flex min-w-0 flex-[999_1_520px] flex-col gap-7">
          <div className="flex flex-wrap gap-2.5 text-[13px] text-ink-2">
            <span className="inline-flex items-center gap-2 rounded-full bg-subtle px-3 py-1.5">
              <span className="h-2 w-2 rounded-full bg-good" aria-hidden="true" />{d.homeChipData}</span>
            <span className="inline-flex items-center rounded-full bg-subtle px-3 py-1.5">{d.homeChipFunds(meta.managers.length)}</span>
          </div>
          <h1 className="display text-[clamp(46px,7vw,92px)] leading-[0.94] font-black uppercase">{d.homeTitle}</h1>
          <p className="max-w-[560px] text-[19px] leading-[1.55] text-ink-2">{d.homeLead}</p>
          <div className="flex flex-wrap gap-3">
            <a href="#/strategy" className={btn.cta}>{d.homeCta}</a>
            <a href="#/strategy/compare" className={btn.outline}>{d.homeSelf}</a>
          </div>
          <div className="flex flex-wrap gap-x-6 gap-y-2 text-[14px] text-ink-2">{d.homeTicks.map((x) => <Check key={x}>{x}</Check>)}</div>
        </div>
        <div className="flex min-w-0 flex-[1_1_400px] justify-center lg:justify-end"><QuickEstimate /></div>
      </section>

      <section className="bg-subtle/70 px-4 py-16 sm:px-8 dark:bg-card/40">
        <div className="mx-auto flex max-w-[1176px] flex-col gap-8">
          <h2 className="display text-[34px] sm:text-[40px]">{d.howTitle}</h2>
          <ol className="stagger grid gap-5 md:grid-cols-3">
            {d.howSteps.map((s, i) => (
              <li key={s.t} className="lift-card flex flex-col gap-2.5 rounded-[20px] bg-card p-6 shadow-soft">
                <span className="num grid h-10 w-10 place-items-center rounded-full bg-navy font-bold text-lime dark:bg-hero">{i + 1}</span>
                <h3 className="text-[20px] font-bold">{s.t}</h3>
                <p className="leading-[1.55] text-ink-2">{s.d}</p>
              </li>))}
          </ol>
          <div className="grid gap-5 md:grid-cols-2">
            <a href="#/strategy" className="group lift-card flex flex-col gap-2.5 rounded-[20px] bg-hero p-7 text-hero-fg no-underline">
              <span className="text-[13px] font-semibold tracking-[0.06em] text-lime uppercase">{d.entryMine.kicker}</span>
              <span className="text-[24px] font-bold"><Arrowed>{d.entryMine.title}</Arrowed></span>
              <span className="leading-[1.55] text-hero-muted">{d.entryMine.text}</span>
            </a>
            <a href="#/strategy/compare" className="group lift-card flex flex-col gap-2.5 rounded-[20px] border border-line bg-card p-7 text-ink no-underline hover:border-ink">
              <span className="text-[13px] font-semibold tracking-[0.06em] text-ink-2 uppercase">{d.entrySelf.kicker}</span>
              <span className="text-[24px] font-bold"><Arrowed>{d.entrySelf.title}</Arrowed></span>
              <span className="leading-[1.55] text-ink-2">{d.entrySelf.text}</span>
            </a>
          </div>
        </div>
      </section>

      <section className="mx-auto flex w-full max-w-[1240px] flex-col gap-7 px-4 pt-16 pb-6 sm:px-8">
        <h2 className="display text-[34px] sm:text-[40px]">{d.plainTitle}</h2>
        <div className="stagger grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {d.plain.map((x) => (
            <div key={x.t} className="lift-card flex flex-col gap-2 rounded-[20px] border border-line bg-card p-6">
              <b className="text-[18px] text-ink">{x.t}</b>
              <span className="leading-[1.55] text-ink-2">{x.d}</span>
            </div>))}
        </div>
      </section>
      <section className="mx-auto w-full max-w-[1176px] px-4 pt-6 pb-14 sm:px-8"><Disclaimer /></section>
    </div>);
}
