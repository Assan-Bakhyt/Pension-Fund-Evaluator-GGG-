import { useMemo, useState, type FormEvent, type ReactNode } from "react";
import { Area, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, type FcOption, type Forecast as F, type ForecastIn } from "../api";
import { Advanced, Badge, Card, ErrorBox, Fold, HelpTip, Loading, NoteChip, NumberField, PageHeader, Range, ResultHero, Segmented, SelectField, Stat, Table } from "../components/ui";
import { grouped, kzt, kztAxis, kztShort, month, pct } from "../format";
import { useT } from "../i18n";
import { Unverified, useEligibility, useEntities, useRegText } from "../entities";
import { retireAgeFor, useChoices } from "../state";
import { useTheme } from "../theme";
import { GlowDefs, useChart } from "../components/chart";

function Fan({ opt, base, unit, mk }: { opt: FcOption; base: FcOption; unit: "nominal" | "real"; mk: string }) {
  const t = useT();
  const rows = useMemo(() => opt[unit].map((r, i) => ({
    age: r.age, outer: [r.p5, r.p95], inner: [r.p25, r.p75], p50: r.p50, enpf: base[unit][i]?.p50,
  })), [opt, base, unit]);
  const c = useChart();
  const axis = c.axis;
  const names: Record<string, string> = { outer: t.fc.outer, inner: t.fc.inner, p50: t.fc.p50, enpf: t.fc.medBench(t.common.bench) };
  return (
    <div className="rounded-[18px] bg-[#101d36] p-3 sm:p-4 dark:bg-[#0a1624]"><ResponsiveContainer width="100%" height={380}>
      <ComposedChart data={rows} margin={{ top: 8, right: 12, left: 8, bottom: 0 }}>
        <GlowDefs id="glow-fan" />
        <CartesianGrid {...c.grid} />
        <XAxis dataKey="age" {...axis} tickFormatter={(a: number) => t.fc.ageTick(a)} minTickGap={28} />
        <YAxis {...axis} tickFormatter={(v) => kztAxis(v)} width={64} domain={["auto", "auto"]} />
        <Tooltip cursor={c.cursor} contentStyle={{ background: "#ffffff", border: "0", borderRadius: 14, fontSize: 13, color: "#0e1a33",
          boxShadow: "0 10px 30px rgba(0,0,0,0.35)" }} labelStyle={{ color: "#5a6578", fontWeight: 600 }}
          labelFormatter={(a) => t.fc.ageTick(a)}
          formatter={(v: number | number[], k: string) => [Array.isArray(v) ? `${kztShort(v[0])} – ${kztShort(v[1])}` : kztShort(v), names[k] ?? k]} />
        <Area type="monotone" dataKey="outer" stroke="none" fill={c.colour(mk)} fillOpacity={0.14} isAnimationActive animationDuration={1100} animationEasing="ease-out" />
        <Area type="monotone" dataKey="inner" stroke="none" fill={c.colour(mk)} fillOpacity={0.26} isAnimationActive animationDuration={1100} animationEasing="ease-out" />
        <Line type="monotone" dataKey="p50" stroke={c.colour(mk)} strokeWidth={3.2} filter="url(#glow-fan)" dot={false} isAnimationActive animationDuration={1100} animationEasing="ease-out" />
        <Line type="monotone" dataKey="enpf" stroke={c.palette.benchmark} strokeWidth={2.2} strokeDasharray="8 5" dot={{ r: 3, fill: c.palette.benchmark, strokeWidth: 0 }} isAnimationActive animationDuration={1100} animationEasing="ease-out" />
      </ComposedChart>
    </ResponsiveContainer></div>
  );
}

/** Legend with markers: the two bands, the company's median and ENPF's median (dashed, with dots). */
function FanLegend({ mk, name }: { mk: string; name: string }) {
  const { colors } = useTheme();
  const { colour } = useEntities();
  const t = useT();
  const b = t.common.bench;
  const item = (marker: ReactNode, text: string) => <span key={text} className="flex items-center gap-2">{marker}{text}</span>;
  return (
    <div className="flex flex-wrap gap-x-5 gap-y-1.5 text-xs text-steel">
      {item(<span className="h-3 w-5 rounded-[3px]" style={{ background: colour(mk), opacity: 0.35 }} />, t.fc.inner)}
      {item(<span className="h-3 w-5 rounded-[3px]" style={{ background: colour(mk), opacity: 0.15 }} />, t.fc.outer)}
      {item(<svg width="22" height="8" aria-hidden="true"><line x1="0" y1="4" x2="22" y2="4" stroke={colour(mk)} strokeWidth={3} /></svg>, `${t.fc.p50} · ${name}`)}
      {item(<svg width="22" height="8" aria-hidden="true"><line x1="0" y1="4" x2="22" y2="4" stroke={colors.benchmark} strokeWidth={2.2} strokeDasharray="8 5" /><circle cx="11" cy="4" r="3" fill={colors.benchmark} /></svg>, t.fc.medBench(b))}
    </div>);
}

export default function Forecast() {
  const { meta, choices, set: setShared } = useChoices();
  const t = useT();
  const elig = useEligibility().data;
  const b = t.common.bench;
  const lim = meta.forecast_limits;
  const text = useRegText();
  const rule = meta.transfer_rule;
  const startAge = choices.age != null && choices.age >= lim.min_age && choices.age < lim.max_retire_age ? choices.age : 35;
  // Only companies that can take this saver's savings (statuses from the core, /api/eligibility)
  const managers = meta.managers.filter((m) => elig?.statuses[m.key]?.allocatable ?? true);
  const [inp, setInp] = useState<ForecastIn>({ manager: choices.manager, age: startAge,
    retire_age: retireAgeFor(startAge, choices.retireAge, lim.max_retire_age), balance: choices.amount,
    salary: choices.salary, contribution_rate: 0.1, share: 0.5 });
  const manager = managers.some((m) => m.key === inp.manager) ? inp.manager : (managers[0]?.key ?? inp.manager);
  const [unit, setUnit] = useState<"nominal" | "real">("real");
  const [res, setRes] = useState<{ data?: F; error?: unknown; loading: boolean }>({ loading: false });
  const set = (p: Partial<ForecastIn>) => {
    setInp((s) => ({ ...s, ...p }));
    // The same age, savings, salary and retirement age are used on the Compare page
    setShared({ ...(p.age != null && p.age >= lim.min_age && p.age <= 100 && { age: p.age }), ...(p.balance != null && p.balance > 0 && { amount: p.balance }),
      ...(p.salary != null && { salary: p.salary }), ...(p.retire_age != null && p.retire_age > lim.min_age && p.retire_age <= lim.max_retire_age && { retireAge: p.retire_age }) });
  };
  const name = meta.managers.find((m) => m.key === manager)?.label ?? manager;

  const run = (e?: FormEvent) => {
    e?.preventDefault();
    setRes({ loading: true });
    api.forecast({ ...inp, manager }).then((data) => setRes({ data, loading: false })).catch((error) => setRes({ error, loading: false }));
  };

  const d = res.data;
  const w = d?.options.with_manager, bo = d?.options.enpf_only;
  const real = unit === "real";
  const fin = real ? "final_real" : "final_nominal";

  return (
    <>
      <PageHeader eyebrow={t.fc.eyebrow} title={t.fc.title}
        right={<NoteChip>{t.fc.badge}</NoteChip>}
        lead={t.fc.lead(month(meta.as_of))} />

      <Card as="section">
        <form onSubmit={run} className="flex flex-col gap-5">
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            <NumberField label={t.fc.age} value={inp.age} min={lim.min_age} max={lim.max_retire_age - 1} onChange={(v) => set({ age: v })} suffix={t.fc.years} />
            <NumberField label={t.fc.retire} value={inp.retire_age} min={lim.min_age + 1} max={lim.max_retire_age} onChange={(v) => set({ retire_age: v })} suffix={t.fc.years} />
            <NumberField money label={t.fc.balance} value={inp.balance} min={0} onChange={(v) => set({ balance: v })} suffix="₸"
              help={t.ux.savingsHelp} />
            <NumberField money label={t.fc.salary} value={inp.salary} min={0} onChange={(v) => set({ salary: v })} suffix="₸"
              help={t.ux.salaryHelp} />
            <SelectField label={t.fc.manager} value={manager} onChange={(v) => set({ manager: v })}
              options={managers.map((m) => ({ value: m.key, label: m.label }))} />
            <div className="flex flex-col gap-1.5 sm:col-span-2">
              <label htmlFor="share" className="text-sm font-medium text-steel">{t.fc.share(name)}<span className="num font-semibold text-ink">{pct(inp.share, 0)}</span></label>
              <Range id="share" min={0} max={1} step={0.05} value={inp.share} onChange={(v) => set({ share: v })} />
            </div>
          </div>
          <p className="flex flex-wrap items-center gap-1.5 text-sm text-ink-2">{t.ux.fcRule}
            <HelpTip>{text(rule.statement, rule.statement_i18n)}{!rule.verified && <Unverified />} {t.fc.transfer}</HelpTip></p>
          <Fold summary={t.ux.fcAdv}>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <NumberField label={t.fc.rate} value={Math.round(inp.contribution_rate * 1000) / 10} min={0} max={50}
                onChange={(v) => set({ contribution_rate: v / 100 })} suffix="%"
                hint={d ? t.fc.rateHintRun(kzt(d.monthly_contribution)) : t.fc.rateHint} />
            </div>
          </Fold>
          <div><button type="submit" className="min-h-12 w-full rounded-ui bg-navy px-8 text-base font-semibold text-navy-fg shadow-btn hover:opacity-90 sm:w-auto">{t.ux.calc}</button></div>
        </form>
      </Card>

      {res.error ? <ErrorBox error={res.error} /> : res.loading ? <Loading /> : !d || !w || !bo ? (
        <p className="text-sm text-steel">{t.fc.empty}</p>
      ) : (
        <>
          <ResultHero label={t.ux.likely(d.inputs.retire_age)}
            items={[
              { label: t.ux.fcWith(pct(d.inputs.share, 0), name), value: kzt(w.final_real.p50), strong: true },
              { label: t.ux.allStay(b), value: kzt(bo.final_real.p50) },
            ]}>
            {t.ux.range(kzt(w.final_real.p5), kzt(w.final_real.p95))}
          </ResultHero>

          <Card className="flex flex-col gap-4">
            <div className="flex flex-wrap items-end justify-between gap-4">
              <h2 className="text-[20px] font-medium">{t.fc.rangeTitle}</h2>
              <Segmented label={t.fc.amounts} value={unit} onChange={setUnit}
                options={[{ value: "real", label: t.fc.todayPrices }, { value: "nominal", label: t.fc.nominal }]} />
            </div>
            <Fan opt={w} base={bo} unit={unit} mk={manager} />
            <FanLegend mk={manager} name={name} />
          </Card>

          <Advanced summary={t.ux.fcDetails}>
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
          </Advanced>
        </>
      )}
    </>
  );
}
