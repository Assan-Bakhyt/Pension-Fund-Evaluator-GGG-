import { useMemo, useState, type FormEvent } from "react";
import { Area, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, type FcOption, type Forecast as F, type ForecastIn } from "../api";
import { AccentCard, Badge, Card, ErrorBox, Loading, NumberField, PageHeader, Segmented, SelectField, Stat, Table } from "../components/ui";
import { grouped, kzt, kztShort, month, pct } from "../format";
import { useT } from "../i18n";
import { Unverified, useEntities, useRegText } from "../entities";
import { useChoices } from "../state";
import { useTheme } from "../theme";

function Fan({ opt, base, unit, mk }: { opt: FcOption; base: FcOption; unit: "nominal" | "real"; mk: string }) {
  const { colors } = useTheme();
  const { colour } = useEntities();
  const { meta } = useChoices();
  const t = useT();
  const rows = useMemo(() => opt[unit].map((r, i) => ({
    age: r.age, outer: [r.p5, r.p95], inner: [r.p25, r.p75], p50: r.p50, enpf: base[unit][i]?.p50,
  })), [opt, base, unit]);
  const axis = { stroke: colors.grid, tick: { fill: colors.text, fontSize: 11 }, tickLine: false };
  const names: Record<string, string> = { outer: t.fc.outer, inner: t.fc.inner, p50: t.fc.p50, enpf: t.fc.medBench(t.common.bench) };
  return (
    <ResponsiveContainer width="100%" height={380}>
      <ComposedChart data={rows} margin={{ top: 8, right: 12, left: 8, bottom: 0 }}>
        <CartesianGrid vertical={false} stroke={colors.grid} />
        <XAxis dataKey="age" {...axis} tickFormatter={(a: number) => t.fc.ageTick(a)} minTickGap={28} />
        <YAxis {...axis} tickFormatter={(v) => kztShort(v)} width={84} />
        <Tooltip contentStyle={{ background: "var(--c-card)", border: "1px solid var(--c-line)", borderRadius: 8, fontSize: 12 }}
          labelFormatter={(a) => t.fc.ageTick(a)}
          formatter={(v: number | number[], k: string) => [Array.isArray(v) ? `${kztShort(v[0])} – ${kztShort(v[1])}` : kztShort(v), names[k] ?? k]} />
        <Area dataKey="outer" stroke="none" fill={colour(mk)} fillOpacity={0.12} isAnimationActive={false} />
        <Area dataKey="inner" stroke="none" fill={colour(mk)} fillOpacity={0.22} isAnimationActive={false} />
        <Line dataKey="p50" stroke={colour(mk)} strokeWidth={2.4} dot={false} isAnimationActive={false} />
        <Line dataKey="enpf" stroke={colour(meta.benchmark.key)} strokeWidth={2.6} strokeDasharray="6 4" dot={false} isAnimationActive={false} />
      </ComposedChart>
    </ResponsiveContainer>
  );
}

export default function Forecast() {
  const { meta, choices } = useChoices();
  const t = useT();
  const b = t.common.bench;
  const lim = meta.forecast_limits;
  const text = useRegText();
  const rule = meta.transfer_rule;
  const startAge = choices.age != null && choices.age >= lim.min_age && choices.age < lim.max_retire_age ? choices.age : 35;
  const [inp, setInp] = useState<ForecastIn>({ manager: choices.manager, age: startAge, retire_age: Math.max(63, startAge + 1), balance: choices.amount,
    salary: 400_000, contribution_rate: 0.1, share: 0.5 });
  const [unit, setUnit] = useState<"nominal" | "real">("real");
  const [res, setRes] = useState<{ data?: F; error?: unknown; loading: boolean }>({ loading: false });
  const set = (p: Partial<ForecastIn>) => setInp((s) => ({ ...s, ...p }));
  const name = meta.managers.find((m) => m.key === inp.manager)?.label ?? inp.manager;

  const run = (e?: FormEvent) => {
    e?.preventDefault();
    setRes({ loading: true });
    api.forecast(inp).then((data) => setRes({ data, loading: false })).catch((error) => setRes({ error, loading: false }));
  };

  const d = res.data;
  const w = d?.options.with_manager, bo = d?.options.enpf_only;
  const real = unit === "real";
  const fin = real ? "final_real" : "final_nominal";

  return (
    <>
      <PageHeader eyebrow={t.fc.eyebrow} title={t.fc.title}
        right={<span className="rounded-ui border border-orange px-3 py-1.5 text-xs font-semibold tracking-wide text-orange">{t.fc.badge}</span>}
        lead={t.fc.lead(month(meta.as_of))} />

      <Card as="section">
        <form onSubmit={run} className="flex flex-col gap-5">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <NumberField label={t.fc.age} value={inp.age} min={lim.min_age} max={lim.max_retire_age - 1} onChange={(v) => set({ age: v })} suffix={t.fc.years} />
            <NumberField label={t.fc.retire} value={inp.retire_age} min={lim.min_age + 1} max={lim.max_retire_age} onChange={(v) => set({ retire_age: v })} suffix={t.fc.years} />
            <NumberField label={t.fc.balance} value={inp.balance} min={0} onChange={(v) => set({ balance: v })} suffix="₸" />
            <NumberField label={t.fc.salary} value={inp.salary} min={0} onChange={(v) => set({ salary: v })} suffix="₸" />
            <NumberField label={t.fc.rate} value={Math.round(inp.contribution_rate * 1000) / 10} min={0} max={50}
              onChange={(v) => set({ contribution_rate: v / 100 })} suffix="%"
              hint={d ? t.fc.rateHintRun(kzt(d.monthly_contribution)) : t.fc.rateHint} />
            <SelectField label={t.fc.manager} value={inp.manager} onChange={(v) => set({ manager: v })}
              options={meta.managers.map((m) => ({ value: m.key, label: m.label }))} />
            <div className="flex flex-col gap-1.5 sm:col-span-2">
              <label htmlFor="share" className="text-xs font-medium text-steel">{t.fc.share(name)}<span className="num text-ink">{pct(inp.share, 0)}</span></label>
              <input id="share" type="range" min={0} max={1} step={0.05} value={inp.share} onChange={(e) => set({ share: Number(e.target.value) })} className="min-h-10" />
            </div>
          </div>
          <p className="text-xs leading-relaxed text-steel">{text(rule.statement, rule.statement_i18n)}{!rule.verified && <Unverified />} {t.fc.transfer}</p>
          <div><button type="submit" className="min-h-11 rounded-ui bg-navy px-5 text-sm font-medium text-navy-fg shadow-btn hover:opacity-90">{t.fc.run("10 000")}</button></div>
        </form>
      </Card>

      {res.error ? <ErrorBox error={res.error} /> : res.loading ? <Loading /> : !d || !w || !bo ? (
        <p className="text-sm text-steel">{t.fc.empty}</p>
      ) : (
        <>
          <AccentCard label={t.fc.plainLabel}>
            {t.fc.plain(inp.retire_age, kzt(w[fin].p5), kzt(w[fin].p95), real, pct(inp.share, 0), name, kzt(w[fin].p50), kzt(bo[fin].p50), b)}
          </AccentCard>

          <Card className="flex flex-col gap-4">
            <div className="flex flex-wrap items-end justify-between gap-4">
              <h2 className="text-[20px] font-medium">{t.fc.rangeTitle}</h2>
              <Segmented label={t.fc.amounts} value={unit} onChange={setUnit}
                options={[{ value: "real", label: t.fc.todayPrices }, { value: "nominal", label: t.fc.nominal }]} />
            </div>
            <Fan opt={w} base={bo} unit={unit} mk={inp.manager} />
            <div className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-steel">
              <span>{t.fc.fanLegend(name, b)}</span>
            </div>
          </Card>

          <Card>
            <h2 className="mb-4 text-[20px] font-medium">{t.fc.breakdownTitle(inp.retire_age, real)}</h2>
            <div className="grid gap-5 sm:grid-cols-3">
              <Stat tone="ink" label={t.fc.partStart} value={kzt(inp.balance)} />
              <Stat tone="ink" label={t.fc.partContrib} value={kzt(real ? w.contributions_real : w.contributions_nominal_median)} />
              <Stat tone={(real ? w.growth_real_median : w.growth_nominal_median) < 0 ? "bad" : "seafoam"} label={t.fc.partGrowth}
                value={kzt(real ? w.growth_real_median : w.growth_nominal_median)} />
            </div>
            <p className="mt-4 text-xs text-steel">
              {(real ? w.growth_real_median : w.growth_nominal_median) < 0 && <>{t.fc.negGrowth} </>}{t.fc.approx}
            </p>
          </Card>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <h2 className="mb-3 text-[20px] font-medium">{t.fc.atAge(inp.retire_age, real)}</h2>
              <Table head={t.fc.head(name, b)}
                rows={(["p5", "p25", "p50", "p75", "p95"] as const).map((p) => [p.toUpperCase(), kzt(w[fin][p]), kzt(bo[fin][p])])} />
              <p className="mt-3 text-sm text-ink-2">{t.fc.contrib(kzt(w.contributions_real), kzt(w.contributions_nominal_median), b)}</p>
            </Card>
            <Card>
              <h2 className="mb-3 text-[20px] font-medium">{t.fc.assumptions} <Badge tone="warn">{t.fc.model}</Badge></h2>
              <ul className="list-disc space-y-1.5 pl-5 text-sm text-ink-2">
                <li>{t.fc.a1(grouped(d.paths), d.seed)}</li>
                <li>{t.fc.a2(name, b, d.block_months, month(d.history_from), month(d.history_to), d.history_months)}</li>
                <li>{t.fc.a3(b)}</li>
                <li>{t.fc.a4}</li>
                <li>{t.fc.a5}</li>
              </ul>
            </Card>
          </div>
        </>
      )}
    </>
  );
}
