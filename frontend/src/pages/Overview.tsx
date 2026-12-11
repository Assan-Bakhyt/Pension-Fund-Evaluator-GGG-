import { useEffect, useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Scatter, ScatterChart,
  Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { api, type Mix as M, type Overview as O, type Spec } from "../api";
import { Advanced, Badge, Card, Details, ErrorBox, Fade, Formula, Loading, NumberField, PageHeader, Range, ResultHero, SectionTitle,
  Segmented, SelectField, Stat, StepTitle, Table } from "../components/ui";
import { Picker, Step1, StatusBadge, StatusReason, WindowLine, useEligibility, useEntities, useMix } from "../entities";
import { day, kzt, kztAxis, month, monthShort, num, pct, pp } from "../format";
import { useNames, useT } from "../i18n";
import { useAsync, useChoices, useDebounced, useSelection } from "../state";
import { useTheme } from "../theme";
import { PillTip, useChart } from "../components/chart";

const ANIM = { isAnimationActive: true, animationDuration: 550, animationEasing: "ease-out" as const };

/** Headline manager (one of the ticked ones), savings and window. */
export function Controls({ withWindow = true, withSavings = true, tickedOnly = false, withManager = true }:
  { withWindow?: boolean; withSavings?: boolean; tickedOnly?: boolean; withManager?: boolean }) {
  const { meta, choices, set } = useChoices();
  const { ipm, focus } = useSelection();
  const labels = useNames();
  const t = useT();
  const options = (tickedOnly ? ipm : meta.managers.map((m) => m.key)).map((k) => ({ value: k, label: labels[k] }));
  return (
    <div className="flex flex-wrap items-end gap-4">
      {withManager && options.length > 0 && (
        <SelectField label={tickedOnly ? t.v3.focus : t.controls.manager} value={(tickedOnly ? focus : choices.manager) ?? ""}
          onChange={(v) => set({ manager: v })} options={options} />)}
      {withSavings && (
        <NumberField money label={t.controls.savings} suffix="₸" value={choices.amount} min={1}
          onChange={(v) => v > 0 && set({ amount: v })} />)}
      {withWindow && (
        <Segmented label={t.controls.period(month(meta.as_of)).replace(/^\d · /, "")} value={choices.window}
          onChange={(v) => set({ window: v })}
          options={meta.windows.map((w) => ({ value: w, label: t.controls.win(w) }))} />
      )}
    </div>
  );
}

/** Wide enough for labels at the end of each line (phones use the legend only). */
function useWide(min = 640) {
  const [w, setW] = useState(() => innerWidth >= min);
  useEffect(() => { const on = () => setW(innerWidth >= min); addEventListener("resize", on); return () => removeEventListener("resize", on); }, [min]);
  return w;
}



/** Funds on the chart, in register order (the API returns only the ticked ones). */
function useShown(data: O) {
  const { meta } = useChoices();
  return meta.entities.map((e) => e.data_key).filter((k) => data.series[k]);
}

const CHART_H = 360, PLOT_TOP = 8, PLOT_H = CHART_H - PLOT_TOP - 30;   // 30 = height of the month axis

function GrowthChart({ data, view, mix, only }: { data: O; view: "growth" | "annual"; mix?: M; only?: string[] }) {
  const c = useChart();
  const { style } = useEntities();
  const { meta } = useChoices();
  const labels = useNames();
  const t = useT();
  const keys = useShown(data).filter((k) => !only || only.includes(k));
  const names: Record<string, string> = { ...labels, prices: t.ov.prices, __mix: t.mix.mixLine };

  const rows = useMemo(() => {
    const byMonth: Record<string, Record<string, number | string>> = {};
    for (const k of keys) for (const p of data.series[k]?.path ?? []) (byMonth[p.month] ??= { month: p.month })[k] = p.value;
    for (const p of data.prices) (byMonth[p.month] ??= { month: p.month }).prices = p.value;
    for (const p of (data.mode === "real" ? mix?.path_real : mix?.path) ?? []) (byMonth[p.month] ??= { month: p.month }).__mix = p.value;
    return Object.values(byMonth).sort((a, b) => String(a.month).localeCompare(String(b.month)));
  }, [data, mix]); // eslint-disable-line react-hooks/exhaustive-deps

  const years = useMemo(() => {
    const byYear: Record<number, Record<string, number>> = {};
    for (const k of keys) for (const y of data.annual[k] ?? []) (byYear[y.year] ??= { year: y.year })[k] = y.return;
    return Object.values(byYear);
  }, [data]); // eslint-disable-line react-hooks/exhaustive-deps

  // Layout only (no finance): a fixed value range for the axis, so the pixel row of every line end is known and
  // the end-of-line labels can be spread at least 17px apart instead of overlapping.
  const lineKeys = [...keys, ...(mix ? ["__mix"] : [])];
  const domain = useMemo(() => {
    const all = rows.flatMap((r) => [...lineKeys, "prices"].map((k) => Number(r[k])).filter(Number.isFinite));
    const lo = Math.min(...all), hi = Math.max(...all);
    // round tick step (1, 2, 2.5 or 5 × 10^k) so the axis reads 3 млн, 3,5 млн, 4 млн … — never 2,86 / 3,46 / 4,06
    const mag = 10 ** Math.floor(Math.log10((hi - lo) / 5 || 1));
    const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((st) => (hi - lo) / st <= 6) ?? 10 * mag;
    return [Math.floor(lo / step) * step, Math.ceil(hi / step) * step, step] as [number, number, number];
  }, [rows, lineKeys.join()]); // eslint-disable-line react-hooks/exhaustive-deps
  const ticks = useMemo(() => {
    const out: number[] = [];
    for (let v = domain[0]; v <= domain[1] + domain[2] / 2; v += domain[2]) out.push(v);
    return out;
  }, [domain]);
  const labelY = useMemo(() => {
    const last = rows[rows.length - 1] ?? {};
    const [lo, hi] = domain;
    const ys = lineKeys.map((k) => ({ k, y: PLOT_TOP + ((hi - Number(last[k])) / (hi - lo)) * PLOT_H }))
      .filter((x) => Number.isFinite(x.y)).sort((a, b) => a.y - b.y);
    for (let i = 1; i < ys.length; i++) ys[i].y = Math.max(ys[i].y, ys[i - 1].y + 17);
    const over = (ys[ys.length - 1]?.y ?? 0) - (PLOT_TOP + PLOT_H);
    if (over > 0) for (const x of ys) x.y -= over;
    return Object.fromEntries(ys.map((x) => [x.k, x.y]));
  }, [rows, domain, lineKeys.join()]); // eslint-disable-line react-hooks/exhaustive-deps

  const axis = c.axis;
  const wide = useWide();

  if (view === "annual") {
    return (
      <div className="rounded-[18px] bg-[#101d36] p-3 sm:p-4 dark:bg-[#0a1624]"><ResponsiveContainer width="100%" height={360}>
        <BarChart data={years} margin={{ top: 8, right: 8, left: 8, bottom: 0 }} barGap={2}>
          <CartesianGrid {...c.grid} />
          <XAxis dataKey="year" {...axis} />
          <YAxis {...axis} tickFormatter={(v) => pct(v, 0)} width={48} />
          <ReferenceLine y={0} stroke={c.zero} />
          <Tooltip cursor={{ fill: "rgba(255,255,255,0.06)" }} content={<PillTip valueFormat={(v) => pct(v, 1)} nameFormat={(k) => names[k]} colourOf={c.colour} />} />
          {keys.map((k) => {
            const s = style(k);
            return <Bar key={k} dataKey={k} fill={c.colour(k)} fillOpacity={s.opacity} radius={[6, 6, 0, 0]} {...ANIM} />;
          })}
        </BarChart>
      </ResponsiveContainer></div>
    );
  }
  // End labels in ink for contrast; the line colour is carried by the marker next to the name
  const endLabel = (k: string) => (p: { x?: number; index?: number }) => {
    if (p.index !== rows.length - 1 || p.x == null || labelY[k] == null) return <g />;
    const s = k === "__mix" ? { stroke: c.scenario, opacity: 1 } : { ...style(k), stroke: c.colour(k) };
    return (
      <g>
        <circle cx={p.x + 10} cy={labelY[k]} r={4} fill={s.stroke} fillOpacity={Math.max(s.opacity, 0.6)} />
        <text x={p.x + 18} y={labelY[k] + 4} fontSize={13} fontWeight={600} fill="#ffffff">{names[k]}</text>
      </g>);
  };
  return (
    <div className="rounded-[18px] bg-[#101d36] p-3 sm:p-4 dark:bg-[#0a1624]"><ResponsiveContainer width="100%" height={CHART_H}>
      <LineChart data={rows} margin={{ top: PLOT_TOP, right: wide ? 150 : 8, left: wide ? 8 : 0, bottom: 0 }}>
        <CartesianGrid {...c.grid} />
        <XAxis dataKey="month" {...axis} tickFormatter={monthShort} minTickGap={40} />
        <YAxis {...axis} tickFormatter={(v) => kztAxis(v)} width={wide ? 64 : 52} domain={[domain[0], domain[1]]} ticks={ticks} allowDataOverflow />
        <Tooltip cursor={c.cursor} itemSorter={(i) => -(i.value as number)} content={<PillTip labelFormat={month}
          valueFormat={(v) => kzt(v)} nameFormat={(k) => (k === "prices" ? t.ov.prices : names[k])}
          colourOf={(k) => (k === "__mix" ? c.scenario : k === "prices" ? c.text : c.colour(k))} />} />
        <Line dataKey="prices" stroke={c.text} strokeWidth={1.4} strokeDasharray="2 4" dot={false} {...ANIM} />
        {keys.map((k) => {
          const s = style(k);
          return <Line key={k} type="monotone" dataKey={k} stroke={c.colour(k)} strokeWidth={s.width + 0.4} strokeDasharray={s.dash}
            strokeOpacity={s.opacity} dot={false} connectNulls={false} label={wide ? endLabel(k) : undefined} {...ANIM} />;
        })}
        {mix && <Line type="monotone" dataKey="__mix" stroke={c.scenario} strokeWidth={meta.registry.scenario_line_width} strokeDasharray="7 4"
          dot={false} label={wide ? endLabel("__mix") : undefined} {...ANIM} />}
      </LineChart>
    </ResponsiveContainer></div>
  );
}

function Legendary({ data, prices, mix, only, extrasOnly = false }:
  { data: O; prices: boolean; mix?: M; only?: string[]; extrasOnly?: boolean }) {
  const { colors } = useTheme();
  const { style, scenario } = useEntities();
  const elig = useEligibility().data;
  const labels = useNames();
  const t = useT();
  const keys = useShown(data).filter((k) => !extrasOnly && (!only || only.includes(k)));
  const item = (key: string, color: string, dash: string | undefined, text: string, w: number, opacity = 1, suffix = "") => (
    <span key={key} className="flex items-center gap-2">
      <svg width="22" height="8" aria-hidden="true"><line x1="0" y1="4" x2="22" y2="4" stroke={color} strokeWidth={w}
        strokeDasharray={dash} strokeOpacity={opacity} /></svg>{text}{suffix}
    </span>);
  return (
    <div className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-steel">
      {keys.map((k) => {
        const s = style(k);
        const st = elig?.statuses[k]?.status;
        const suffix = st === "unavailable_age" ? ` (${t.v3.notAvailable})` : "";
        return st === "closed_to_new_transfers"
          ? <span key={k} className="flex items-center gap-2">{item(k + "l", s.stroke, s.dash, labels[k], s.width)}<span className="text-bad" title={t.v3.status.closed_to_new_transfers}>⚠</span></span>
          : item(k, s.stroke, s.dash, labels[k], s.width, s.opacity, suffix);
      })}
      {mix && !extrasOnly && item("__mix", scenario, "7 4", t.mix.mixLine, 3)}
      {prices && item("prices", colors.text, "2 4", t.ov.prices, 1.4)}
    </div>
  );
}

/** "Risk, in plain words" summary (F4), from the same /api/risk numbers as the Risk page. */
function RiskSummary({ focus }: { focus: string }) {
  const { choices } = useChoices();
  const { keys } = useSelection();
  const t = useT();
  const labels = useNames();
  const q = useAsync(() => api.risk({ manager: focus, keys, window: choices.window, amount: choices.amount }),
    [focus, keys.join(), choices.window, choices.amount]);
  const f = q.data?.funds[focus];
  const name = labels[focus];
  return (
    <Card className="flex flex-col">
      <SectionTitle title={t.ov.riskTitle} lead={t.ov.riskLead(name)} />
      {q.error ? <ErrorBox error={q.error} /> : !f ? <Loading rows={2} /> : (
        <Fade busy={q.loading} className="flex flex-1 flex-col divide-y divide-line">
          {[[t.rk.worstFall, kzt(f.fall.loss_kzt), `${pct(f.fall.depth, 1)} · ${month(f.fall.peak_month)} → ${month(f.fall.bottom_month)}`, "text-bad"],
            [t.rk.backAfter, f.fall.recovery_months == null ? t.rk.notYet : t.rk.months(f.fall.recovery_months), t.rk.fromBottom,
              f.fall.recovery_months == null ? "text-bad" : "text-ink"],
            [t.rk.swing, `±${pct(f.vol, 1)}`, t.rk.level(t.common.risk[f.risk_level] ?? f.risk_level), "text-ink"]].map(([label, value, sub, tone]) => (
            <div key={label} className="flex items-baseline justify-between gap-4 py-3 first:pt-0">
              <div className="min-w-0"><div className="text-sm text-ink-2">{label}</div><div className="text-xs text-steel">{sub}</div></div>
              <div className={`num shrink-0 text-[22px] font-medium ${tone}`}>{value}</div>
            </div>))}
        </Fade>
      )}
      <a href="#/risk" className="mt-5 self-start text-sm font-medium text-ink underline underline-offset-4 hover:no-underline">{t.ov.riskMore}</a>
    </Card>
  );
}

/** Move only part of the savings (GA1 Week 8: buy-and-hold vs rebalancing, diversification). */
function SplitCard({ focus }: { focus: string }) {
  const { choices } = useChoices();
  const { keys } = useSelection();
  const t = useT();
  const labels = useNames();
  const status = useEligibility().data?.statuses[focus];
  const [share, setShare] = useState(0.5);
  const s = useDebounced(share);
  const locked = status ? !status.allocatable : false;
  const q = useAsync(() => locked ? Promise.resolve(undefined) :
    api.split({ manager: focus, keys, window: choices.window, amount: choices.amount, share: s }),
    [focus, keys.join(), choices.window, choices.amount, s, locked]);
  const d = q.data;
  const name = labels[focus];
  return (
    <Card className="flex flex-col">
      <SectionTitle title={t.ov.splitTitle} lead={t.ov.splitLead} />
      {locked ? (
        <div className="flex flex-col gap-2"><StatusBadge k={focus} /><p className="text-sm text-ink-2">{t.v3.lockedSplit(name)}</p></div>
      ) : (<>
        <label htmlFor="split" className="text-sm font-medium text-steel">{t.ov.splitShare(name)}: <span className="num text-ink">{pct(share, 0)}</span></label>
        <Range id="split" min={0} max={1} step={0.05} value={share} onChange={setShare} className="mt-1" />
        {q.error ? <ErrorBox error={q.error} /> : !d ? <Loading rows={2} /> : (
          <Fade busy={q.loading || s !== share} className="mt-3 flex flex-col gap-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <Stat label={t.ov.splitYou(pct(d.share, 0))} value={kzt(d.one_off_kzt)} />
              <Stat tone="ink" label={t.ov.splitAllEnpf(t.common.bench)} value={kzt(d.all_enpf_kzt)} />
              <Stat tone="ink" label={t.ov.splitAllMgr(name)} value={kzt(d.all_manager_kzt)} />
            </div>
            <p className="text-sm text-ink-2">{t.ov.splitSwing(pct(d.vol_mix, 1), pct(d.vol_average, 1))}</p>
            <p className="text-xs text-steel">{t.ov.splitRebal(pct(d.share, 0), kzt(d.rebalanced_kzt))} <b className="font-semibold">{t.ov.splitNote}</b></p>
          </Fade>
        )}
      </>)}
    </Card>
  );
}

/** Every ticked fund on one picture: growth a year vs typical yearly swing (same window). */
function RiskReturnMap({ data, focus, mix }: { data: O; focus: string | null; mix?: M }) {
  const c = useChart();
  const { style } = useEntities();
  const { meta } = useChoices();
  const labels = useNames();
  const t = useT();
  const pts = useShown(data).filter((k) => data.specialists[k]).map((k) => {
    const s = data.specialists[k] as Spec;
    return { key: k, x: s.vol, y: s.cagr, label: labels[k], color: c.colour(k), opacity: style(k).opacity };
  });
  if (mix && mix.window.months != null && mix.window.months >= 12)
    pts.push({ key: "__mix", x: mix.vol, y: mix.cagr, label: t.mix.mixLine, color: c.scenario, opacity: 1 });
  const below = new Set(pts.filter((p, i) => pts.some((q, j) => j < i && Math.abs(q.x - p.x) < 0.008 && Math.abs(q.y - p.y) < 0.008)).map((p) => p.key));
  const axis = c.axis;
  const Dot = (p: { cx?: number; cy?: number; payload?: (typeof pts)[number] }) => {
    if (p.cx == null || p.cy == null || !p.payload) return <g />;
    const strong = p.payload.key === focus || p.payload.key === meta.benchmark.key || p.payload.key === "__mix";
    return (
      <g>
        <circle cx={p.cx} cy={p.cy} r={strong ? 7 : 5.5} fill={p.payload.color} fillOpacity={p.payload.opacity} stroke="#101d36" strokeWidth={2} />
        <text x={below.has(p.payload.key) ? p.cx : p.cx + 10} y={below.has(p.payload.key) ? p.cy - 12 : p.cy + 4}
          textAnchor={below.has(p.payload.key) ? "middle" : "start"} fontSize={12} fill="#ffffff" fontWeight={strong ? 600 : 400}>{p.payload.label}</text>
      </g>);
  };
  return (
    <div className="rounded-[18px] bg-[#101d36] p-3 sm:p-4 dark:bg-[#0a1624]"><ResponsiveContainer width="100%" height={300}>
      <ScatterChart margin={{ top: 10, right: 110, left: 8, bottom: 18 }}>
        <CartesianGrid {...c.grid} />
        <XAxis type="number" dataKey="x" {...axis} tickFormatter={(v) => pct(v, 1)} domain={["auto", "auto"]}
          label={{ value: t.ov.xAxis, position: "insideBottom", offset: -10, fill: c.text, fontSize: 12 }} />
        <YAxis type="number" dataKey="y" {...axis} tickFormatter={(v) => pct(v, 1)} domain={["auto", "auto"]} width={56}
          label={{ value: t.ov.yAxis, angle: -90, position: "insideLeft", fill: c.text, fontSize: 12, dy: 60 }} />
        <ZAxis range={[60, 60]} />
        <Tooltip cursor={false} content={<PillTip valueFormat={(v) => pct(v, 2)}
          nameFormat={(k) => (k === "x" ? t.ov.xAxis : t.ov.yAxis)} colourOf={() => "#0e1a33"} />} />
        <Scatter data={pts} shape={Dot} {...ANIM} />
      </ScatterChart>
    </ResponsiveContainer></div>
  );
}

function Swatch({ k }: { k: string }) {
  const { style } = useEntities();
  const s = style(k);
  return <span aria-hidden="true" className="mr-2 inline-block h-2.5 w-2.5 rounded-sm align-middle" style={{ background: s.stroke, opacity: s.opacity }} />;
}

function Specialists({ d, focus, mix }: { d: O; focus: string | null; mix?: M }) {
  const { meta } = useChoices();
  const { byKey } = useEntities();
  const elig = useEligibility().data;
  const labels = useNames();
  const t = useT();
  const [onlyAvail, setOnlyAvail] = useState(false);
  const order = useShown(d).filter((k) => !onlyAvail || elig?.statuses[k]?.status === "available");
  const ipmOrder = order.filter((k) => k !== meta.benchmark.key);
  const head = [t.ov.specHead[0], t.v3.statusCol, t.v3.typeCol, ...t.ov.specHead.slice(1)];
  const type = (k: string) => { const p = byKey[k]?.portfolio_type; return p ? (t.v3.type[p] ?? p) : "—"; };
  const name = (k: string) => <span className="whitespace-nowrap"><Swatch k={k} />{labels[k]}</span>;
  return (
    <Details summary={t.ov.specialists}>
      <div className="flex flex-col gap-8">
        <label className="flex items-center gap-2 text-sm text-ink-2">
          <input type="checkbox" checked={onlyAvail} onChange={(e) => setOnlyAvail(e.target.checked)} className="h-5 w-5" />{t.v3.onlyAvailable}
        </label>
        <Table head={head} align={["l", "l", "l"]}
          rows={order.map((k) => {
            const s = d.specialists[k];
            const lead = [name(k), <StatusBadge key="s" k={k} />, type(k)];
            if (!s) return [...lead, "—", "—", "—", "—", "—", "—", "—", "—", "—", "—", "—", "—", "—"];
            return [...lead, s.months, pct(s.cagr, 2), pct(s.vol, 2), `${num(s.sharpe)} ± ${num(s.sharpe_se)}`, num(s.sortino),
              pct(s.mdd, 1), s.beta == null ? "—" : `${num(s.beta)} (${num(s.beta_lo)} … ${num(s.beta_hi)})`,
              s.r2 == null ? "—" : num(s.r2), s.corr == null ? "—" : num(s.corr), s.te == null ? "—" : pct(s.te, 2),
              s.ir == null ? "—" : num(s.ir), pct(s.hit_rate, 0), num(s.autocorr)];
          }).concat(mix ? [[<span key="m" className="whitespace-nowrap font-medium">{t.mix.mixLine}</span>, "—", "—",
            mix.window.months ?? "—", pct(mix.cagr, 2), pct(mix.vol, 2), `${num(mix.sharpe)} ± ${num(mix.sharpe_se)}`, "—",
            pct(mix.mdd, 1), "—", "—", "—", "—", "—", "—", "—"]] : [])} />
        <dl className="grid gap-x-8 gap-y-2 text-xs text-steel md:grid-cols-2">
          {t.ov.glossary.map(([k, v]) => <div key={k}><dt className="inline font-medium text-ink-2">{k}: </dt><dd className="inline">{v}</dd></div>)}
        </dl>
        <div>
          <h3 className="mb-2 text-sm font-medium">{t.ov.m2TableTitle}</h3>
          <Table head={t.ov.head(Math.round(meta.confidence * 100))}
            rows={ipmOrder.map((k) => {
              const v = d.m2_all[k];
              return [name(k), pp(v?.point), v ? `${pp(v.lo)} … ${pp(v.hi)}` : "—", v?.months ?? "—",
                v ? v.p_value.toFixed(3) : "—", v?.p_holm != null ? v.p_holm.toFixed(3) : "—",
                v ? <Badge tone={v.distinguishable ? "good" : "warn"}>{v.distinguishable ? t.ov.beyond : t.ov.within}</Badge> : "—"];
            })} />
          {focus && <p className="mt-3 text-xs text-steel">{t.ov.footnote(d.m2_all[focus]?.block, d.m2_all[focus]?.draws)}</p>}
        </div>
      </div>
    </Details>
  );
}

function HonestyStrip({ d, focus }: { d: O; focus: string | null }) {
  const { meta } = useChoices();
  const labels = useNames();
  const t = useT();
  const dropped = d.honesty.dropped_in_window;
  const later = d.honesty.after_end_waiting_for_macro;
  return (
    <section aria-label={t.ov.honestyTitle} className="rounded-ui border border-line bg-subtle px-5 py-4 text-xs leading-relaxed text-steel">
      <div className="mb-1 font-medium text-ink-2">{t.ov.honestyTitle}</div>
      <ul className="flex flex-col gap-0.5">
        {t.ov.honesty(meta.pull_dates.map(day).join(", ")).map((x) => <li key={x}>· {x}</li>)}
        <li>· {month(d.window.start)} – {month(d.window.end)} · {t.ov.sameWindow}</li>
        <li>· {t.v3.registryAsOf(day(meta.registry.as_of))}</li>
        {focus && dropped.length > 0 && <li>· {t.ov.dropped(labels[focus], month(dropped[0]), month(dropped[dropped.length - 1]), dropped.length)}</li>}
        {later.length > 0 && <li>· {t.ov.waiting(later.map(month).join(", "))}</li>}
      </ul>
      <a href="#/data" className="mt-2 inline-block font-medium text-ink underline underline-offset-4 hover:no-underline">{t.ov.aboutLink}</a>
    </section>
  );
}

export default function Overview() {
  const { meta, choices, set } = useChoices();
  const { keys, ipm, focus } = useSelection();
  const labels = useNames();
  const t = useT();
  const b = t.common.bench;
  const [mode, setMode] = useState<"nominal" | "real">("nominal");
  const none = keys.length === 0;
  const q = useAsync(() => none ? Promise.resolve(undefined) :
    api.overview({ manager: focus, keys, window: choices.window, mode, amount: choices.amount }),
    [focus, keys.join(), choices.window, mode, choices.amount]);
  const d = q.data, k = d?.kpi, m2 = k?.m2;
  const name = focus ? labels[focus] : "";
  const mq = useMix();
  const mix = mq.active && mq.data && d && mq.data.window.start === d.window.start && mq.data.window.end === d.window.end
    ? mq.data : undefined;
  const status = useEligibility().data?.statuses[focus ?? ""];
  // Phones: by default only ENPF and the chosen company on the chart (five lines are unreadable at 390px)
  const wide = useWide();
  const [showAll, setShowAll] = useState(false);
  const only = !wide && !showAll && focus ? [meta.benchmark.key, focus] : undefined;

  return (
    <>
      <PageHeader eyebrow={t.ov.eyebrow(month(meta.as_of))} title={t.ov.title} lead={t.ux.ovLead} />

      <Card><Step1 /></Card>
      <Card><Picker /></Card>

      <Card className="flex flex-col gap-5" as="section">
        <StepTitle n="3" title={t.ux.resultTitle} lead={t.ux.resultLead} />

        {none || !focus ? <p className="text-[15px] text-ink-2">{t.ux.pickIpm}</p>
          : q.error ? <ErrorBox error={q.error} /> : !d ? <Loading /> : (
          <Fade busy={q.loading} className="flex flex-col gap-5">
            {k ? (
              <ResultHero label={`${t.ux.heroLabel(month(k.window.start), month(k.window.end))}${mode === "real" ? t.ov.todayPrices : ""}`}
                action={ipm.length > 1 ? (
                  <label className="flex items-center gap-2 text-[15px] font-semibold text-white">
                    {t.ux.compareWith}
                    <select value={focus} onChange={(e) => set({ manager: e.target.value })}
                      className="min-h-10 rounded-ui border-0 bg-white px-3 pr-8 text-base font-medium text-[#111a4a]">
                      {ipm.map((x) => <option key={x} value={x}>{labels[x]}</option>)}
                    </select>
                  </label>) : undefined}
                items={[
                  { label: t.ux.diff(name, k.gain_vs_benchmark >= 0), strong: true,
                    value: `${k.gain_vs_benchmark >= 0 ? "+" : "−"}${kzt(Math.abs(k.gain_vs_benchmark))}` },
                  { label: t.ux.stay(b), value: kzt(k.final_benchmark) },
                  { label: t.ux.move(name), value: kzt(k.final) },
                ]}>
                {t.ux.heroStart(kzt(choices.amount))}{m2 ? (m2.distinguishable ? t.ux.reliable : t.ux.notReliable) : t.ux.fewMonths}
                {d.window.limited_by && (
                  <span className="mt-2 flex items-start gap-2 text-[16px] font-normal text-white">
                    <span aria-hidden="true">ⓘ</span>{t.ux.limited(labels[d.window.limited_by])}</span>)}
              </ResultHero>
            ) : <p className="text-[15px] text-ink-2">{t.v3.noIpm(b)}</p>}
            {status && !status.allocatable && (
              <div className="flex flex-col gap-1 rounded-ui bg-subtle px-4 py-3"><StatusBadge k={focus} /><StatusReason k={focus} /></div>)}
            <div className="flex flex-col gap-3">
              <h3 className="text-[17px] font-medium text-ink">{t.ux.chartTitle(kzt(choices.amount))}{mode === "real" && t.ov.todayPrices}</h3>
              <figure className="m-0 min-w-0">
                <GrowthChart data={d} view="growth" mix={mix} only={only} />
                <div className="mt-3"><Legendary data={d} prices mix={mix} only={only} extrasOnly={wide} /></div>
              </figure>
              {!wide && (
                <button type="button" onClick={() => setShowAll((v) => !v)}
                  className="min-h-10 self-start rounded-ui border border-line bg-card px-3 text-sm font-medium text-ink hover:bg-subtle">
                  {showAll ? t.ux.showLess : t.ux.showAll}</button>)}
            </div>
          </Fade>
        )}
      </Card>

      {d && (
        <Advanced summary={t.ux.adv}>
          <Card className="flex flex-col gap-4">
            <div className="flex flex-wrap items-end gap-3">
              <Controls withSavings={false} withManager={false} />
              <Segmented label={t.ov.returns} value={mode} onChange={setMode}
                options={[{ value: "nominal", label: t.ov.nominal }, { value: "real", label: t.ov.real }]} />
              {meta.rule_defined && (
                <Segmented label={t.ov.overlay} value="off" onChange={() => undefined}
                  options={[{ value: "off", label: t.ov.off }, { value: "on", label: t.ov.net }]} />)}
            </div>
            <WindowLine w={d.window} />
          </Card>

          {k && (
            <Card className="flex flex-col gap-6">
              <div className="grid grid-cols-2 gap-x-6 gap-y-7 lg:grid-cols-4">
                <Stat label={t.ov.cagr(name)} value={pct(k.cagr, 2)} sub={t.ov.cagrSub(b, pct(k.cagr_benchmark, 2))}
                  tip={<>{t.ov.cagrTip}<Formula>(1 + total return)^(12 / months) − 1</Formula></>} />
                <Stat label={t.ov.gain} value={kzt(k.gain)} sub={t.ov.gainSub(`${k.gain_vs_benchmark >= 0 ? "+" : "−"}${kzt(Math.abs(k.gain_vs_benchmark))}`, b)}
                  tip={<>{t.ov.gainTip}</>} />
                <Stat label={t.ov.m2(b)} value={pp(m2?.point)}
                  sub={m2 ? t.ov.m2Sub(Math.round(m2.level * 100), pp(m2.lo), pp(m2.hi)) : t.ov.tooFew}
                  tip={<>{t.ov.m2TipA}<Formula>Sharpe(IPM) × σ(ENPF) + rf − r(ENPF)</Formula>{t.ov.m2TipB}</>} />
                <Stat label={t.ov.mdd} tone="bad" value={pct(k.mdd, 1)} sub={`${b} ${pct(k.mdd_benchmark, 1)}`}
                  tip={<>{t.ov.mddTip}<Formula>min(wealth / running peak − 1)</Formula></>} />
              </div>
              {m2 && (
                <p className="border-t border-line pt-4 text-[15px] leading-relaxed text-ink-2">
                  {t.ov.answer(month(k.window.start), month(k.window.end), name, pp(m2.point), m2.point >= 0, b)}
                  {m2.distinguishable ? t.ov.distinct : t.ov.notDistinct}{" "}{t.ov.realLine(pp(k.m2_real))}
                </p>)}
            </Card>)}

          <Card className="flex flex-col gap-4">
            <h3 className="text-[17px] font-medium text-ink">{t.ov.figAnnual}{mode === "real" && t.ov.todayPrices}</h3>
            <figure className="m-0 min-w-0">
              <GrowthChart data={d} view="annual" />
              <div className="mt-3"><Legendary data={d} prices={false} /></div>
            </figure>
          </Card>

          {focus && (
            <div className="grid gap-4 lg:grid-cols-2">
              <RiskSummary focus={focus} />
              <SplitCard focus={focus} />
            </div>)}

          <Card>
            <SectionTitle title={t.ov.scatterTitle} lead={t.ov.scatterLead} />
            <Fade busy={q.loading}><RiskReturnMap data={d} focus={focus} mix={mix} /></Fade>
          </Card>

          <a href="#/composition" className="group rounded-ui border border-line bg-card p-5 no-underline shadow-sm transition-colors hover:border-fog">
            <div className="flex items-center justify-between font-medium text-ink">{t.ov.cards[1][0]}
              <span aria-hidden="true" className="transition-transform group-hover:translate-x-0.5">→</span></div>
            <p className="mt-1 text-sm text-steel">{t.ov.cards[1][1]}</p>
          </a>

          <Specialists d={d} focus={focus} mix={mix} />
          <HonestyStrip d={d} focus={focus} />
        </Advanced>
      )}
    </>
  );
}
