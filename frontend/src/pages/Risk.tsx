import { useMemo } from "react";
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, type Point, type Risk as R, type RiskFund } from "../api";
import { AccentCard, Advanced, Card, ErrorBox, Formula, InfoTip, Loading, PageHeader } from "../components/ui";
import { kzt, month, monthShort, pct, pp } from "../format";
import { useNames, useT } from "../i18n";
import { useEntities } from "../entities";
import { useAsync, useChoices, useSelection } from "../state";
import { useTheme } from "../theme";
import { Controls } from "./Overview";

const LEVEL_COLOUR = ["var(--c-seafoam)", "var(--c-steel)", "var(--c-warn)"];

function RiskScale({ data, labels }: { data: R; labels: Record<string, string> }) {
  const t = useT();
  const bands = data.risk_bands;
  const levels = bands.map((b) => b.label);
  const lvl = (l: string) => t.common.risk[l] ?? l;
  return (
    <div>
      <div className="grid grid-cols-3 gap-1" role="img"
        aria-label={Object.entries(data.funds).map(([k, f]) => `${labels[k]}: ${lvl(f.risk_level)}`).join("; ")}>
        {levels.map((l, i) => (
          <div key={l} className="flex flex-col gap-2">
            <div className="h-2 rounded-ui" style={{ background: LEVEL_COLOUR[i] ?? LEVEL_COLOUR[2] }} />
            <div className="text-sm font-medium text-ink">{lvl(l)}</div>
            <div className="num text-xs text-steel">
              {i === 0 ? t.rk.under(pct(bands[0].upper, 0)) : bands[i].upper == null ? t.rk.andMore(pct(bands[i - 1].upper, 0))
                : t.rk.range(pct(bands[i - 1].upper, 0), pct(bands[i].upper, 0))}
            </div>
            <div className="flex flex-col gap-1">
              {Object.entries(data.funds).filter(([, f]) => f.risk_level === l).map(([k, f]) => (
                <span key={k} className="num text-sm text-ink-2">● {labels[k]} · {pct(f.vol, 1)}</span>))}
            </div>
          </div>))}
      </div>
    </div>
  );
}

function Rolling({ title, a, b, labels, fmt , keys }: { title: string; a: Point[]; b: Point[]; labels: [string, string]; fmt: (v: number) => string ; keys: [string, string] }) {
  const { colors } = useTheme();
  const { colour } = useEntities();
  const rows = useMemo(() => {
    const m: Record<string, Record<string, number | string>> = {};
    for (const p of a) (m[p.month] ??= { month: p.month }).a = p.value;
    for (const p of b) (m[p.month] ??= { month: p.month }).b = p.value;
    return Object.values(m).sort((x, y) => String(x.month).localeCompare(String(y.month)));
  }, [a, b]);
  const axis = { stroke: colors.grid, tick: { fill: colors.text, fontSize: 12 }, tickLine: false };
  // Layout only: round tick steps (1%, 2%, 2.5%, 5%, 10%) so the axis reads 0%, 2%, 4%, 6% — never 0, 2, 3, 5, 6
  const { ticks, domain } = useMemo(() => {
    const vals = [...a, ...b].map((p) => p.value);
    const lo = Math.min(0, ...vals), hi = Math.max(0, ...vals);
    const step = [0.01, 0.02, 0.025, 0.05, 0.1, 0.2].find((s) => (hi - lo) / s <= 6) ?? 0.5;
    const from = Math.floor(lo / step) * step, to = Math.ceil(hi / step) * step;
    const out: number[] = [];
    for (let v = from; v <= to + step / 2; v += step) out.push(Math.round(v * 1e6) / 1e6);
    return { ticks: out, domain: [from, to] as [number, number] };
  }, [a, b]);
  return (
    <figure className="m-0 min-w-0">
      <figcaption className="mb-2 text-sm font-medium text-ink">{title}</figcaption>
      <ResponsiveContainer width="100%" height={220}>
        <LineChart data={rows} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid vertical={false} stroke={colors.grid} />
          <XAxis dataKey="month" {...axis} tickFormatter={monthShort} minTickGap={36} />
          <YAxis {...axis} tickFormatter={fmt} width={46} ticks={ticks} domain={domain} />
          <ReferenceLine y={0} stroke={colors.text} />
          <Tooltip contentStyle={{ background: "var(--c-card)", border: "1px solid var(--c-line)", borderRadius: 8, fontSize: 12 }}
            labelFormatter={(m) => month(String(m))} formatter={(v: number, k: string) => [fmt(v), k === "a" ? labels[0] : labels[1]]} />
          <Line dataKey="a" stroke={colour(keys[0])} strokeWidth={2.2} dot={false} isAnimationActive={false} />
          <Line dataKey="b" stroke={colour(keys[1])} strokeWidth={2.6} strokeDasharray="6 4" dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
      <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-xs text-steel">
        {[0, 1].map((i) => (
          <span key={i} className="flex items-center gap-2">
            <svg width="22" height="8" aria-hidden="true"><line x1="0" y1="4" x2="22" y2="4" stroke={colour(keys[i])}
              strokeWidth={i ? 2.6 : 2.2} strokeDasharray={i ? "6 4" : undefined} /></svg>{labels[i]}
          </span>))}
      </div>
    </figure>
  );
}

function FundRisk({ f, name, amount, varLevel, part }:
  { f: RiskFund; name: string; amount: number; varLevel: number; part: "basic" | "extra" }) {
  const t = useT();
  const p = pct(varLevel, 0);
  return (
    <Card as="article" className="flex flex-col gap-4">
      <h3 className="text-[20px] leading-tight font-medium">{name}</h3>
      <dl className="grid gap-4 text-sm sm:grid-cols-2">
        {part === "basic" ? (<>
        <div><dt className="text-steel">{t.rk.worstFall}</dt>
          <dd className="num mt-0.5 text-[22px] font-medium text-bad">{kzt(f.fall.loss_kzt)}</dd>
          <dd className="text-xs text-steel">{pct(f.fall.depth, 1)} · {month(f.fall.peak_month)} → {month(f.fall.bottom_month)}</dd></div>
        <div><dt className="text-steel">{t.rk.backAfter}</dt>
          <dd className={`num mt-0.5 text-[22px] font-medium ${f.fall.recovery_months == null ? "text-bad" : "text-ink"}`}>{f.fall.recovery_months == null ? t.rk.notYet : t.rk.months(f.fall.recovery_months)}</dd>
          <dd className="text-xs text-steel">{t.rk.fromBottom}</dd></div>
        <div><dt className="flex items-center gap-1 text-steel">{t.rk.swing}
            <InfoTip>{t.rk.swingTip}<Formula>SD(monthly returns, n−1) × √12</Formula></InfoTip></dt>
          <dd className="num mt-0.5 text-[22px] font-medium text-ink">±{pct(f.vol, 1)}</dd>
          <dd className="text-xs text-steel">{t.rk.level(t.common.risk[f.risk_level] ?? f.risk_level)}</dd></div>
        </>) : (<>
        <div><dt className="flex items-center gap-1 text-steel">{t.rk.badMonth(p)}
            <InfoTip>{t.rk.varTip(p)}<Formula>{t.rk.varFormula(p)}</Formula></InfoTip></dt>
          <dd className="num mt-0.5 text-[22px] font-medium text-ink">{kzt(f.var_kzt)}</dd>
          <dd className="num text-xs text-steel">{t.rk.varSub(pct(f.var, 2), kzt(amount), pct(f.worst_month, 2), month(f.worst_month_at))}</dd></div>
        <div className="sm:col-span-2"><dt className="text-steel">{t.rk.afterInfl}</dt>
          <dd className={`num mt-0.5 text-[22px] font-medium ${f.real_cagr >= 0 ? "text-seafoam" : "text-bad"}`}>{t.rk.perYear(pct(f.real_cagr, 2, true))}</dd>
          <dd className="text-xs text-steel">{t.rk.realSub(f.real_cagr >= 0, pct(f.cagr, 2))}</dd></div>
        </>)}
      </dl>
    </Card>
  );
}

export default function Risk() {
  const { meta, choices } = useChoices();
  const { keys: ticked } = useSelection();
  const t = useT();
  const labels = useNames();
  const b = t.common.bench;
  // Same common window as the Compare page: the ticked funds plus this manager (product v3 §4)
  const keys = ticked.includes(choices.manager) ? ticked : [...ticked, choices.manager];
  const q = useAsync(() => api.risk({ manager: choices.manager, keys, window: choices.window, amount: choices.amount }),
    [choices.manager, keys.join(), choices.window, choices.amount]);
  const d = q.data;
  const mgr = d?.funds[choices.manager], ben = d?.funds[meta.benchmark.key];
  const name = labels[choices.manager];

  return (
    <>
      <PageHeader eyebrow={t.rk.eyebrow(month(meta.as_of))} title={t.rk.title} lead={t.rk.lead(b)} />
      <Card><Controls withWindow={false} /></Card>
      {q.error ? <ErrorBox error={q.error} /> : !d || !mgr || !ben ? <Loading /> : (
        <>
          <AccentCard plain label={t.rk.accentLabel}>
            {t.rk.accent(kzt(choices.amount), name, kzt(Math.abs(mgr.fall.loss_kzt)), pct(mgr.fall.depth, 1), month(mgr.fall.peak_month),
              month(mgr.fall.bottom_month), mgr.fall.recovery_months, pct(ben.fall.depth, 1), b)}
          </AccentCard>

          <div className="grid gap-4 lg:grid-cols-2">
            <FundRisk part="basic" f={mgr} name={name} amount={choices.amount} varLevel={d.var_level} />
            <FundRisk part="basic" f={ben} name={labels[meta.benchmark.key]} amount={choices.amount} varLevel={d.var_level} />
          </div>

          <Advanced summary={t.ux.rkDetails}>
          <Card><Controls withManager={false} withSavings={false} /></Card>
          <div className="grid gap-4 lg:grid-cols-2">
            <FundRisk part="extra" f={mgr} name={name} amount={choices.amount} varLevel={d.var_level} />
            <FundRisk part="extra" f={ben} name={labels[meta.benchmark.key]} amount={choices.amount} varLevel={d.var_level} />
          </div>

          <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
            <Card>
              <h2 className="text-[20px] font-medium">{t.rk.scaleTitle}</h2>
              <p className="mt-1 mb-5 text-sm text-steel">{t.rk.scaleSub(month(d.window.start), month(d.window.end))}</p>
              <RiskScale data={d} labels={labels} />
            </Card>
            <Card>
              <h2 className="flex items-center gap-1 text-[20px] font-medium">{t.rk.m2Title}
                <InfoTip>{t.rk.m2Tip}<Formula>M² = Sharpe(IPM) × σ(ENPF) + rf − r(ENPF)</Formula></InfoTip></h2>
              <p className="mt-2 text-sm leading-relaxed text-ink-2">
                {t.rk.m2Text(pct(d.m2.sigma_benchmark, 1), name, pct(d.m2.manager_return_at_benchmark_risk, 2),
                  pct(d.m2.benchmark_return, 2), pp(d.m2.alpha), kzt(d.m2.alpha_kzt_per_year), b)}
              </p>
              <p className="mt-3 text-xs text-steel">{t.rk.m2Note}</p>
            </Card>
          </div>

          <Card className="grid gap-6 md:grid-cols-2">
            <Rolling title={t.rk.rollRet} a={mgr.rolling_return} b={ben.rolling_return}
              labels={[name, labels[meta.benchmark.key]]} keys={[choices.manager, meta.benchmark.key]} fmt={(v) => pct(v, 0)} />
            <Rolling title={t.rk.rollVol} a={mgr.rolling_vol} b={ben.rolling_vol}
              labels={[name, labels[meta.benchmark.key]]} keys={[choices.manager, meta.benchmark.key]} fmt={(v) => pct(v, 0)} />
          </Card>
          </Advanced>
        </>
      )}
    </>
  );
}
