// Strategy B1 (RULE_CARD.md): today's recommended split between ENPF/NBK and private managers, and how the same
// rule did on past months. Every number comes from /api/strategy (pfe.core.strategy); nothing is computed here.
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { ChartPanel, GlowDefs, PillTip, useChart } from "../components/chart";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, type Strategy as S } from "../api";
import { Advanced, Card, ErrorBox, Fade, Loading, PageHeader, ResultHero, StepTitle, Table } from "../components/ui";
import { Logo, useEntities } from "../entities";
import { kzt, kztAxis, month, monthShort, num, pct } from "../format";
import { useNames, useT } from "../i18n";
import { useAsync, useChoices, useDebounced } from "../state";
import Advisor from "./Advisor";
import Personal from "./Personal";

const ORDER = ["strategy", "benchmark", "equal", "gmv"] as const;

// Research basis of the strategy (B1 Rule Card), shown as cited
const BASIS = [
  ["Markowitz (1952) — Portfolio Selection", "https://doi.org/10.1111/j.1540-6261.1952.tb01525.x"],
  ["Ledoit & Wolf (2004) — Honey, I Shrunk the Sample Covariance Matrix", "https://ledoit.net/Honey_2004.pdf"],
  ["Jagannathan & Ma (2003) — Risk Reduction in Large Portfolios", "https://doi.org/10.1111/1540-6261.00580"],
  ["DeMiguel, Garlappi & Uppal (2009) — Optimal Versus Naive Diversification", "https://doi.org/10.1093/rfs/hhm075"],
  ["DNB Working Paper 858 — On the Limits of Hedging Inflation Risk in Investment Portfolios", "https://www.dnb.nl/media/qdfj1nok/working_paper_no-858.pdf"],
  ["Do Pension Funds Beat Inflation? (Annals of Operations Research, 2025)", "https://doi.org/10.1007/s10479-025-07012-w"],
] as const;

function Split({ d }: { d: S["today"] }) {
  const t = useT();
  const labels = useNames();
  const { byKey, colour } = useEntities();
  const held = d.funds.filter((k) => d.weights[k] > 0);
  return (
    <Card className="flex flex-col gap-5">
      <h3 className="text-[17px] font-medium text-ink">{t.st.splitTitle}</h3>
      <div className="flex h-4 w-full overflow-hidden rounded-full bg-subtle" role="img"
        aria-label={held.map((k) => `${labels[k]} ${d.weights_pct[k]}%`).join(", ")}>
        {held.map((k) => <span key={k} style={{ width: `${d.weights_pct[k]}%`, background: colour(k) }} />)}
      </div>
      <Table head={t.st.splitHead} align={["l", "r", "r", "r"]}
        rows={d.funds.filter((k) => d.weights[k] > 0).map((k) => [
          <span key="n" className="flex items-center gap-2">{byKey[k] && <Logo e={byKey[k]} size={22} dim={!d.weights[k]} />}{labels[k]}</span>,
          <span key="w" className={d.weights[k] ? "font-semibold text-ink" : ""}>{d.weights_pct[k]}%</span>,
          kzt(d.kzt[k]),
          pct(d.real_return_by_fund[k], 1, true)])} />
      {d.excluded.length > 0 && (
        <p className="text-sm text-steel">{t.st.excluded}{" "}
          {d.excluded.map((x) => `${labels[x.key]} (${t.st.reasons[x.reason]})`).join(" · ")}</p>)}
      <p className="text-sm text-ink-2">{t.st.keepAll(t.common.bench)}</p>
    </Card>
  );
}

function PastChart({ d, title, note }: { d: S["backtest"]; title: string; note?: ReactNode }) {
  const t = useT();
  const c = useChart();
  const { meta } = useChoices();
  const b = t.common.bench;
  const rows = useMemo(() => {
    const by: Record<string, Record<string, number | string>> = {};
    for (const k of ORDER) for (const p of d.portfolios[k].path) (by[p.month] ??= { month: p.month })[k] = p.value;
    return Object.values(by).sort((x, y) => String(x.month).localeCompare(String(y.month)));
  }, [d]);
  const name = (k: string) => t.st.port[k](b);
  // Lines on the dark panel: the rule glows, ENPF/NBK is dashed (register colours for a dark background)
  const style: Record<string, { stroke: string; width: number; dash?: string; glow?: boolean }> = {
    strategy: { stroke: c.scenario, width: 3.2, glow: true },
    benchmark: { stroke: c.colour(meta.benchmark.key), width: 2.6, dash: "7 5" },
    equal: { stroke: c.palette.rule, width: 1.8 },
    gmv: { stroke: c.palette.classes[2], width: 1.8, dash: "2 4" },
  };
  return (
    <ChartPanel title={title} note={note}
      legend={ORDER.map((k) => ({ label: name(k), colour: style[k].stroke, dashed: !!style[k].dash, width: style[k].width }))}>
      <ResponsiveContainer width="100%" height={300}>
        <LineChart data={rows} margin={{ top: 8, right: 12, left: 4, bottom: 0 }}>
          <GlowDefs />
          <CartesianGrid {...c.grid} />
          <XAxis dataKey="month" {...c.axis} tickFormatter={monthShort} minTickGap={40} />
          <YAxis {...c.axis} tickFormatter={(v) => kztAxis(v)} width={64} domain={["auto", "auto"]} />
          <Tooltip cursor={c.cursor} content={<PillTip labelFormat={month} valueFormat={(v) => kzt(v)} nameFormat={name}
            colourOf={(k) => style[k]?.stroke} />} />
          {ORDER.map((k) => {
            const s = style[k];
            return <Line key={k} type="monotone" dataKey={k} stroke={s.stroke} strokeWidth={s.width} strokeDasharray={s.dash}
              filter={s.glow ? "url(#glow)" : undefined} dot={false} activeDot={{ r: 5, strokeWidth: 0 }} isAnimationActive animationDuration={1100} animationEasing="ease-out" />;
          })}
        </LineChart>
      </ResponsiveContainer>
    </ChartPanel>
  );
}

function Check({ ok, children }: { ok: boolean; children: string }) {
  return (
    <li className="flex items-center gap-2 text-[15px] text-ink">
      <span aria-hidden="true" className={`grid h-5 w-5 place-items-center rounded-full text-xs font-bold text-white ${ok ? "bg-seafoam-600" : "bg-bad"}`}>{ok ? "✓" : "✕"}</span>
      {children}
    </li>);
}

export const SUBS = ["mine", "compare", "b1"] as const;
export type Sub = typeof SUBS[number];

/** The strategy pages (DECISIONS #60, #65): "My strategy" (#/strategy, the quiz and result of the Personalized
 * Strategy), "Choose yourself" (#/strategy/compare, the Advisor calculator with the five objectives) — both in the
 * menu — and "Rule B1" (#/strategy/b1, research rule and backtest; footer link). A section stays mounted once
 * opened, so the quiz answers and the calculator settings survive switching between the two menu items. */
export default function Strategy({ sub }: { sub: string }) {
  const { meta } = useChoices();
  const t = useT();
  const active: Sub = (SUBS as readonly string[]).includes(sub) ? sub as Sub : "mine";
  const [seen, setSeen] = useState<Set<Sub>>(() => new Set([active]));
  useEffect(() => { setSeen((s) => (s.has(active) ? s : new Set([...s, active]))); }, [active]);
  return (
    <>
      {SUBS.filter((s) => seen.has(s)).map((s) => (
        <div key={s} hidden={s !== active} className="flex flex-col gap-8">
          {s === "mine" ? <Personal /> : s === "compare" ? <Advisor /> : <>
            <PageHeader eyebrow={t.st.eyebrow(month(meta.as_of))} title={t.ds.footerLinks.b1} lead={t.st.lead(t.common.bench)} />
            <B1 />
          </>}
        </div>))}
    </>
  );
}

/** Research rule B1 (RULE_CARD.md): today's split from the rule and how it did on past months. */
function B1() {
  const { choices } = useChoices();
  const t = useT();
  const labels = useNames();
  const b = t.common.bench;
  const key = useDebounced(JSON.stringify({ age: choices.age, sex: choices.sex, amount: choices.amount }), 300);
  const q = useAsync(() => api.strategy(JSON.parse(key)), [key]);
  const d = q.data;
  const today = d?.today, past = d?.backtest;

  return (
    <>
        {q.error ? <ErrorBox error={q.error} /> : !d || !today || !past ? <Loading /> : (
          <Fade busy={q.loading} className="flex flex-col gap-8">
            <section className="flex flex-col gap-4" aria-label={t.st.recTitle}>
              <StepTitle n="1" title={t.st.recTitle} lead={t.st.recLead(month(today.window.start), month(today.window.end))} help={t.st.howHelp} />
              <ResultHero label={t.st.heroLabel(month(today.window.start), month(today.window.end))}
                items={[
                  { label: t.st.swingRec, value: `±${pct(today.vol, 1)}`, strong: true },
                  { label: t.st.swingBench(b), value: `±${pct(today.vol_benchmark, 1)}` },
                  { label: t.st.realRec, value: pct(today.real_return, 1, true) },
                ]}>
                {today.fallback ? t.st.fallback(b) : t.st.heroNote(b, pct(today.real_return_benchmark, 1, true))}
              </ResultHero>
              <Split d={today} />
            </section>

            <section className="flex flex-col gap-4" aria-label={t.st.pastTitle}>
              <StepTitle n="2" title={t.st.pastTitle} lead={t.st.pastLead(month(past.window.start), month(past.window.end))} />
              <Card className="flex flex-col gap-5">
                <ul className="flex flex-col gap-2">
                  <Check ok={past.objectives.vol_below_benchmark}>{t.st.objVol(past.objectives.vol_below_benchmark, b)}</Check>
                  <Check ok={past.objectives.real_cagr_nonnegative}>{t.st.objReal(past.objectives.real_cagr_nonnegative)}</Check>
                </ul>
                <p className="text-sm text-steel">{t.st.objNote}</p>
                <Table head={t.st.head} align={["l", "r", "r", "r", "r"]}
                  rows={ORDER.map((k) => {
                    const p = past.portfolios[k];
                    return [<span key="n" className={k === "strategy" ? "font-semibold text-ink" : ""}>{t.st.port[k](b)}</span>,
                      `±${pct(p.vol, 1)}`, pct(p.real_cagr, 1, true), pct(p.mdd, 1), kzt(p.final_kzt)];
                  })} />
              </Card>
              <PastChart d={past} title={t.st.chartTitle(kzt(choices.amount))}
                note={past.test_locked ? t.st.testLocked : undefined} />
            </section>

            <Advanced summary={t.st.adv}>
              <Card>
                <h3 className="mb-3 text-[17px] font-medium text-ink">{t.st.decTitle}</h3>
                <Table head={t.st.decHead} align={["l", "l", "l", "l"]}
                  rows={past.decisions.map((x) => [month(x.decision), month(x.effective),
                    !x.feasible ? t.st.decNone : x.executed ? t.st.decDone : t.st.decSame,
                    x.weights ? Object.entries(x.weights).filter(([, w]) => w > 0.0005)
                      .map(([k, w]) => `${labels[k]} ${pct(w, 0)}`).join(" · ") : "—"])} />
              </Card>
              <Card className="flex flex-col gap-3">
                <h3 className="text-[17px] font-medium text-ink">{t.st.ratiosTitle}</h3>
                <Table head={t.st.ratiosHead}
                  rows={ORDER.map((k) => {
                    const p = past.portfolios[k];
                    return [t.st.port[k](b), `${num(p.sharpe)} ± ${num(p.sharpe_se)}`, num(p.sortino), p.months];
                  })} />
                {past.sharpe_diff && (
                  <p className="text-sm text-ink-2">{t.st.sharpeDiff(num(past.sharpe_diff.point, 2, true), num(past.sharpe_diff.lo, 2, true),
                    num(past.sharpe_diff.hi, 2, true), past.sharpe_diff.zero_inside)}</p>)}
              </Card>
              <div className="grid gap-4 lg:grid-cols-2">
                <Card>
                  <h3 className="mb-3 text-[17px] font-medium text-ink">{t.st.paramsTitle}</h3>
                  <ul className="list-disc space-y-1.5 pl-5 text-sm text-ink-2">
                    {t.st.params(d.params.lookback, d.params.rebalance_every, d.params.min_history,
                      d.excluded_by_register.map((k) => labels[k]).join(", ")).map((x) => <li key={x}>{x}</li>)}
                  </ul>
                  <p className="mt-3 text-xs text-steel">Ledoit–Wolf δ = {num(today.shrinkage, 2)}</p>
                </Card>
                <Card>
                  <h3 className="mb-3 text-[17px] font-medium text-ink">{t.st.basisTitle}</h3>
                  <ul className="space-y-1.5 text-sm">
                    {BASIS.map(([title, url]) => (
                      <li key={url}><a href={url} target="_blank" rel="noreferrer" className="text-ink underline-offset-2 hover:underline">{title}</a></li>))}
                  </ul>
                </Card>
              </div>
              <a href="#/rulelab" className="text-sm font-medium text-ink no-underline hover:underline">{t.st.labLink}</a>
            </Advanced>
          </Fade>
        )}
    </>
  );
}
