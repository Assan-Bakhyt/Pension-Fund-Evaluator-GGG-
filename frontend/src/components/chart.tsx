// Chart look of the redesign (DECISIONS #65): a dark rounded panel, smooth glowing lines, the benchmark dashed,
// faint grid, a white pill tooltip with coloured dots, a legend with small waves at the top right. Only styling:
// the data, scales and formatters stay with each chart. Fund colours are the register's colours for a dark
// background (`colour_dark`), so funds stay recognisable.
import { useMemo, type ReactNode } from "react";
import { useEntities } from "../entities";
import { useChoices } from "../state";
import { PALETTE } from "../theme";

const TEXT = "rgba(226, 232, 244, 0.62)";
const GRID = "rgba(255, 255, 255, 0.07)";

/** Colours and axis/grid/tooltip props for a chart drawn on the dark panel. */
export function useChart() {
  const { meta } = useChoices();
  const { byKey } = useEntities();
  return useMemo(() => ({
    axis: { stroke: "transparent", tick: { fill: TEXT, fontSize: 12 }, tickLine: false, axisLine: false },
    grid: { stroke: GRID, vertical: true },
    zero: "rgba(255, 255, 255, 0.35)",
    text: TEXT,
    palette: PALETTE.dark,
    colour: (k: string) => byKey[k]?.colour_dark ?? "#c9d3ff",
    scenario: meta.registry.scenario_colour_dark,
    cursor: { stroke: "rgba(255,255,255,0.45)", strokeDasharray: "3 4" },
  }), [byKey, meta]);
}

/** Soft glow under the main line (SVG filter; put <GlowDefs /> inside the chart, then filter="url(#glow)"). */
export function GlowDefs({ id = "glow" }: { id?: string }) {
  return (
    <defs>
      <filter id={id} x="-10%" y="-40%" width="120%" height="180%">
        <feGaussianBlur stdDeviation="3.5" result="blur" />
        <feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>
      </filter>
    </defs>);
}

type TipItem = { dataKey?: string | number; name?: string; value?: number | string; color?: string; stroke?: string; fill?: string;
  payload?: Record<string, unknown> };

/** White pill tooltip: the period on top, one row per line with its colour dot, value and name. */
export function PillTip({ active, payload, label, labelFormat, valueFormat, nameFormat, colourOf }: {
  active?: boolean; payload?: TipItem[]; label?: string | number;
  labelFormat?: (l: string) => string; valueFormat: (v: number, key: string) => string; nameFormat?: (key: string) => string;
  colourOf?: (key: string) => string;
}) {
  if (!active || !payload?.length) return null;
  const rows = payload.filter((p) => p.value != null && typeof p.value === "number");
  if (!rows.length) return null;
  return (
    <div className="num min-w-[150px] rounded-[14px] bg-white px-3.5 py-2.5 text-[13px] text-[#0e1a33] shadow-[0_10px_30px_rgba(0,0,0,0.35)]">
      {label != null && <div className="mb-1.5 text-[12px] font-semibold text-[#5a6578]">{labelFormat ? labelFormat(String(label)) : String(label)}</div>}
      <ul className="flex flex-col gap-1">
        {rows.map((p) => {
          const key = String(p.dataKey ?? p.name);
          return (
            <li key={key} className="flex items-center gap-2 whitespace-nowrap">
              <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: colourOf?.(key) ?? p.stroke ?? p.color ?? p.fill }} />
              <b className="font-semibold">{valueFormat(p.value as number, key)}</b>
              {nameFormat && <span className="text-[#5a6578]">{nameFormat(key)}</span>}
            </li>);
        })}
      </ul>
    </div>);
}

/** Legend entry: a small wave in the line's colour (dashed for the benchmark). */
export function Wave({ colour, dashed = false, width = 2.4 }: { colour: string; dashed?: boolean; width?: number }) {
  return (
    <svg width="30" height="12" viewBox="0 0 30 12" aria-hidden="true">
      <path d="M1 9 C6 9 6 3 11 3 S16 9 21 9 S26 3 29 3" fill="none" stroke={colour} strokeWidth={width}
        strokeLinecap="round" strokeDasharray={dashed ? "4 3" : undefined} />
    </svg>);
}

/** The dark chart card: title on the left, legend (and an optional control) on the right, the chart below. */
export function ChartPanel({ title, legend, right, children, note }: {
  title?: ReactNode; legend?: { label: string; colour: string; dashed?: boolean; width?: number }[];
  right?: ReactNode; children: ReactNode; note?: ReactNode;
}) {
  return (
    <figure className="m-0 flex min-w-0 flex-col gap-4 rounded-[22px] border border-white/5 bg-[#101d36] p-5 text-white sm:p-6 dark:bg-[#0a1624]">
      {(title || legend || right) && (
        <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
          {title && <figcaption className="text-[18px] font-bold text-white">{title}</figcaption>}
          <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
            {legend?.map((l) => (
              <span key={l.label} className="flex items-center gap-2 text-[13px] font-medium text-white/85">
                <Wave colour={l.colour} dashed={l.dashed} width={l.width} />{l.label}</span>))}
            {right}
          </div>
        </div>)}
      <div className="min-w-0">{children}</div>
      {note && <div className="text-[13px] text-white/60">{note}</div>}
    </figure>);
}
