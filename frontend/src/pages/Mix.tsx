// Pension mix (product v3 §5): the saver splits savings between ENPF/NBK and several private managers.
// Every number — remainder, metrics, diversification, correlations, contributions — comes from /api/mix.
import { useMemo } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Refused, type Mix as M } from "../api";
import { AccentCard, Card, ErrorBox, Fade, Formula, Loading, PageHeader, SectionTitle, Stat, Table } from "../components/ui";
import { StatusBadge, StatusReason, Unverified, WindowLine, useEligibility, useEntities, useMix, useRegText } from "../entities";
import { kzt, kztShort, month, monthShort, num, pct, pp, share } from "../format";
import { useNames, useT } from "../i18n";
import { useChoices, useSelection } from "../state";
import { useTheme } from "../theme";
import { Controls } from "./Overview";

function mixLabel(d: M, labels: Record<string, string>, benchmark: string) {
  const parts = Object.entries(d.weights_pct).filter(([k, v]) => v > 0 && k !== benchmark);
  return [...parts, [benchmark, d.remainder_pct] as [string, number]]
    .filter(([, v]) => v > 0).map(([k, v]) => `${share(v)} ${labels[k]}`).join(" · ");
}

function WeightRow({ k }: { k: string }) {
  const { choices, set } = useChoices();
  const { colour } = useEntities();
  const labels = useNames();
  const t = useT();
  const s = useEligibility().data?.statuses[k];
  const locked = s ? !s.allocatable : true;
  const v = locked ? 0 : (choices.mix[k] ?? 0);
  const put = (x: number) => set({ mix: { ...choices.mix, [k]: Number.isFinite(x) && x > 0 ? x : 0 } });
  const id = `w-${k}`;
  return (
    <li className={`flex flex-col gap-2 rounded-ui border border-line p-3 ${locked ? "bg-subtle" : "bg-card"}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <label htmlFor={id} className="flex items-center gap-2 text-sm font-medium text-ink">
          <span aria-hidden="true" className="h-3 w-3 rounded-sm" style={{ background: colour(k), opacity: locked ? 0.5 : 1 }} />
          {t.mix.shareOf(labels[k])}
        </label>
        <StatusBadge k={k} />
      </div>
      <div className="flex items-center gap-3" title={locked ? t.mix.lockedTip : undefined}>
        <input id={id} type="range" min={0} max={100} step={5} value={v} disabled={locked}
          onChange={(e) => put(Number(e.target.value))} className="min-h-10 flex-1 disabled:opacity-40" aria-label={t.mix.shareOf(labels[k])} />
        <div className="flex w-24 items-center rounded-ui border border-line bg-card pr-2 focus-within:border-seafoam">
          <input type="number" min={0} max={100} step={1} value={v} disabled={locked} inputMode="decimal"
            onChange={(e) => put(Number(e.target.value))} aria-label={t.mix.shareOf(labels[k])}
            className="num w-full min-w-0 bg-transparent px-2 py-2 text-right text-sm text-ink outline-none disabled:opacity-40" />
          <span className="text-sm text-steel">%</span>
        </div>
      </div>
      {locked && <><p className="text-xs font-medium text-steel">{t.mix.locked}</p><StatusReason k={k} /></>}
    </li>
  );
}

function MixChart({ d }: { d: M }) {
  const { colors } = useTheme();
  const { style, scenario } = useEntities();
  const { meta } = useChoices();
  const labels = useNames();
  const t = useT();
  const parts = Object.keys(d.component_paths);
  const rows = useMemo(() => {
    const by: Record<string, Record<string, number | string>> = {};
    for (const [k, path] of Object.entries(d.component_paths)) for (const p of path) (by[p.month] ??= { month: p.month })[k] = p.value;
    for (const p of d.path) (by[p.month] ??= { month: p.month }).__mix = p.value;
    return Object.values(by).sort((a, b) => String(a.month).localeCompare(String(b.month)));
  }, [d]);
  const names: Record<string, string> = { ...labels, __mix: t.mix.mixLine };
  const axis = { stroke: colors.grid, tick: { fill: colors.text, fontSize: 11 }, tickLine: false };
  return (
    <>
      <ResponsiveContainer width="100%" height={320}>
        <LineChart data={rows} margin={{ top: 8, right: 12, left: 8, bottom: 0 }}>
          <CartesianGrid vertical={false} stroke={colors.grid} />
          <XAxis dataKey="month" {...axis} tickFormatter={monthShort} minTickGap={40} />
          <YAxis {...axis} tickFormatter={(v) => kztShort(v)} width={84} domain={["auto", "auto"]} />
          <Tooltip contentStyle={{ background: "var(--c-card)", border: "1px solid var(--c-line)", borderRadius: 8, fontSize: 12 }}
            labelFormatter={(m) => month(String(m))} formatter={(v: number, k: string) => [kzt(v), names[k]]} itemSorter={(i) => -(i.value as number)} />
          {parts.map((k) => {
            const s = style(k);
            const bench = k === meta.benchmark.key;
            return <Line key={k} dataKey={k} stroke={s.stroke} strokeWidth={bench ? s.width : 1.3} strokeOpacity={bench ? 1 : 0.7}
              dot={false} isAnimationActive={false} />;
          })}
          <Line dataKey="__mix" stroke={scenario} strokeWidth={meta.registry.scenario_line_width} strokeDasharray="7 4" dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
      <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-xs text-steel">
        <span className="flex items-center gap-2"><svg width="22" height="8" aria-hidden="true"><line x1="0" y1="4" x2="22" y2="4" stroke={scenario} strokeWidth={3} strokeDasharray="7 4" /></svg>{t.mix.mixLine}</span>
        {parts.map((k) => (
          <span key={k} className="flex items-center gap-2"><svg width="22" height="8" aria-hidden="true"><line x1="0" y1="4" x2="22" y2="4" stroke={style(k).stroke} strokeWidth={k === meta.benchmark.key ? 3 : 1.5} /></svg>{labels[k]}</span>))}
      </div>
      <p className="mt-1 text-xs text-steel">{t.mix.partNote}</p>
    </>
  );
}

function Correlation({ d }: { d: M }) {
  const labels = useNames();
  const { scenario } = useEntities();
  const t = useT();
  const { keys, cells } = d.correlation;
  return (
    <div className="overflow-x-auto">
      <table className="num border-collapse text-xs">
        <thead><tr><th />{keys.map((k) => <th key={k} scope="col" className="px-2 py-1 text-left font-medium text-steel">{labels[k]}</th>)}</tr></thead>
        <tbody>{keys.map((a, i) => (
          <tr key={a}><th scope="row" className="px-2 py-1 text-left font-medium whitespace-nowrap text-steel">{labels[a]}</th>
            {cells[i].map((c, j) => (
              <td key={j} className="relative min-w-16 px-2 py-2 text-center text-ink">
                <span aria-hidden="true" className="absolute inset-0.5 opacity-60"><span className="block h-full rounded-sm" style={{ background: scenario, opacity: c.strength }} /></span>
                <span className="relative">{num(c.value, 2)}</span>
              </td>))}
          </tr>))}</tbody>
      </table>
      <p className="mt-2 text-xs text-steel">{t.mix.corrNote}</p>
    </div>
  );
}

export default function Mix() {
  const { meta, set } = useChoices();
  const { ipm } = useSelection();
  const labels = useNames();
  const text = useRegText();
  const t = useT();
  const b = t.common.bench;
  const elig = useEligibility().data;
  const q = useMix();
  const d = q.data;
  const refused = q.error instanceof Refused ? (q.error.code === "over_100" ? t.mix.overLimit : t.mix.refused(q.error.message)) : null;
  const anyAvailable = ipm.some((k) => elig?.statuses[k]?.allocatable);
  const presetLabel = (name: string, w: Record<string, number>) => name === "example"
    ? t.mix.preset.example(Object.entries(w).map(([k, v]) => `${share(v)} ${labels[k]}`).join(" · "))
    : t.mix.preset[name]?.(b) ?? name;

  return (
    <>
      <PageHeader eyebrow={t.mix.eyebrow(month(meta.as_of))} title={t.mix.title} lead={t.mix.lead(b)}
        right={<span className="rounded-ui border border-orange px-3 py-1.5 text-xs font-semibold tracking-wide text-orange">{t.mix.badge}</span>} />

      <Card className="flex flex-col gap-5">
        <SectionTitle title={t.mix.weightsTitle} lead={t.mix.weightsLead} />
        <Controls tickedOnly={false} withWindow />
        {!ipm.length || !anyAvailable ? <p className="text-sm text-ink-2">{t.mix.noIpm} <a href="#/overview" className="font-medium text-ink">→</a></p> : (<>
          <ul className="grid gap-3 md:grid-cols-2">{ipm.map((k) => <WeightRow key={k} k={k} />)}</ul>
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-ui border border-line bg-subtle px-4 py-3">
            <span className="text-sm text-ink-2">{t.mix.remainder(b)}</span>
            <span className="num text-[22px] font-medium text-ink">{refused ? "—" : d && !q.pending ? share(d.remainder_pct) : t.mix.remainderWait}</span>
          </div>
          {d && (
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-medium text-steel">{t.mix.presets}:</span>
              {Object.entries(d.presets).map(([name, w]) => (
                <button key={name} type="button" onClick={() => set({ mix: w })}
                  className="min-h-9 rounded-ui border border-line bg-card px-3 text-xs font-medium text-ink-2 hover:bg-subtle">{presetLabel(name, w)}</button>))}
            </div>)}
          {refused && <p role="alert" className="rounded-ui border border-bad/50 px-3 py-2 text-sm text-bad">{refused}</p>}
        </>)}
      </Card>

      {q.error && !refused ? <ErrorBox error={q.error} /> : !d ? (anyAvailable && !refused ? <Loading /> : null) : (
        <Fade busy={q.loading || q.pending} className="flex flex-col gap-8">
          <AccentCard label={t.mix.answerLabel}>
            {t.mix.answer(month(d.window.start), month(d.window.end), mixLabel(d, labels, meta.benchmark.key), kzt(d.amount),
              kzt(d.final_kzt), b, kzt(d.final_benchmark_kzt), pct(d.vol, 1), pct(d.vol_benchmark, 1), pct(d.mdd, 1), pct(d.mdd_benchmark, 1))}
            {d.m2 && t.mix.answerM2(pp(d.m2_magnitude).replace(/^\+/, ""), d.m2.point >= 0, pp(d.m2.lo), pp(d.m2.hi), d.m2.zero_inside)}
          </AccentCard>

          <Card className="flex flex-col gap-5">
            <div className="flex flex-col gap-1">
              <h2 className="text-sm font-medium text-ink">{t.mix.chartTitle(kzt(d.amount))}</h2>
              <WindowLine w={d.window} />
            </div>
            <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_300px]">
              <figure className="m-0 min-w-0"><MixChart d={d} /></figure>
              <div className="grid grid-cols-2 content-start gap-x-6 gap-y-6 lg:grid-cols-1 lg:border-l lg:border-line lg:pl-6">
                <Stat label={t.mix.final} value={kzt(d.final_kzt)} sub={t.mix.finalSub(b, kzt(d.final_benchmark_kzt))} />
                <Stat label={t.mix.cagr} value={pct(d.cagr, 2)} sub={`${b} ${pct(d.cagr_benchmark, 2)}`} />
                <Stat label={t.mix.m2(b)} value={pp(d.m2?.point)}
                  sub={d.m2 ? t.ov.m2Sub(Math.round(d.m2.level * 100), pp(d.m2.lo), pp(d.m2.hi)) : t.ov.tooFew}
                  tip={<>{t.ov.m2TipA}<Formula>Sharpe(mix) × σ(ENPF) + rf − r(ENPF)</Formula>{t.ov.m2TipB}</>} />
                <Stat label={t.mix.vol} tone="ink" value={`±${pct(d.vol, 1)}`} sub={`${b} ±${pct(d.vol_benchmark, 1)}`} />
                <Stat label={t.mix.mdd} tone="bad" value={pct(d.mdd, 1)}
                  sub={`${month(d.worst_fall.peak_month)} → ${month(d.worst_fall.bottom_month)} · ${b} ${pct(d.mdd_benchmark, 1)}`} />
                <Stat label={t.mix.recovery} tone="ink" value={d.recovery_months == null ? t.rk.notYet : t.rk.months(d.recovery_months)} />
                <Stat label={t.mix.sharpe} tone="ink" value={`${num(d.sharpe)} ± ${num(d.sharpe_se)}`} sub={`${b} ${num(d.sharpe_benchmark)}`} />
                <Stat label={t.mix.real} value={pct(d.real_cagr, 2)} sub={`${b} ${pct(d.real_cagr_benchmark, 2)}`} />
              </div>
            </div>
          </Card>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <SectionTitle title={t.mix.divTitle} />
              <p className="text-sm leading-relaxed text-ink-2">
                {d.diversification.meaningful
                  ? t.mix.div(pct(d.diversification.weighted_avg_vol, 1), pct(d.diversification.vol_mix, 1), pp(d.diversification.effect))
                  : t.mix.divNone}
              </p>
              <Formula>(Σ wᵢ·σᵢ) − σ(mix)</Formula>
            </Card>
            <Card>
              <SectionTitle title={t.mix.corrTitle} />
              <Correlation d={d} />
            </Card>
          </div>

          <Card>
            <SectionTitle title={t.mix.contribTitle} />
            <Table head={t.mix.contribHead}
              rows={d.contributions.map((c) => [labels[c.key], pct(c.weight, 0), kzt(c.start_kzt), kzt(c.end_kzt),
                <span key="g" className={c.gain_kzt < 0 ? "text-bad" : "text-seafoam"}>{c.gain_kzt >= 0 ? "+" : "−"}{kzt(Math.abs(c.gain_kzt))}</span>])} />
          </Card>

          <section className="rounded-ui border border-line bg-subtle px-5 py-4 text-xs leading-relaxed text-steel">
            <div className="mb-1 font-medium text-ink-2">{t.mix.rules}</div>
            <ul className="flex flex-col gap-1">
              <li>· {t.mix.several} {text(d.several_ipms_rule.statement, d.several_ipms_rule.statement_i18n)}{!d.several_ipms_rule.verified && <Unverified />}</li>
              <li>· {text(meta.transfer_rule.statement, meta.transfer_rule.statement_i18n)}{!meta.transfer_rule.verified && <Unverified />}</li>
              <li>· {t.mix.oneYear} {text(d.one_year_rule.statement, d.one_year_rule.statement_i18n)}{!d.one_year_rule.verified && <Unverified />}</li>
              <li>· {t.mix.rebalNote}</li>
              <li>· {t.mix.notEvidence}</li>
            </ul>
          </section>
        </Fade>
      )}
    </>
  );
}
