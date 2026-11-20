import { useId, useState, type ReactNode } from "react";
import { useT } from "../i18n";

export function Card({ children, className = "", as: Tag = "section" }:
  { children: ReactNode; className?: string; as?: "section" | "article" | "div" | "figure" }) {
  return <Tag className={`rounded-ui border border-line bg-card p-6 shadow-sm ${className}`}>{children}</Tag>;
}

/** The ONE Signal Orange surface of a screen: its main conclusion. */
export function AccentCard({ label, children }: { label: string; children: ReactNode }) {
  return (
    <section className="rounded-ui bg-orange p-6 text-white shadow-sm" aria-label={label}>
      <div className="mb-2 text-xs font-medium uppercase tracking-wider text-white/85">{label}</div>
      <div className="text-[18px] leading-[1.45] font-medium">{children}</div>
    </section>
  );
}

export function PageHeader({ eyebrow, title, lead, right }:
  { eyebrow: string; title: string; lead?: ReactNode; right?: ReactNode }) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-3xl">
        <div className="text-xs font-medium uppercase tracking-wider text-steel">{eyebrow}</div>
        <h1 className="mt-1 text-[32px] leading-[1.1] font-semibold sm:text-[40px]">{title}</h1>
        {lead && <p className="mt-3 text-[16px] leading-relaxed text-ink-2">{lead}</p>}
      </div>
      {right}
    </header>
  );
}

export function Stat({ label, value, sub, tone = "seafoam", tip }:
  { label: string; value: string; sub?: ReactNode; tone?: "seafoam" | "bad" | "ink"; tip?: ReactNode }) {
  const color = tone === "bad" ? "text-bad" : tone === "ink" ? "text-ink" : "text-seafoam";
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <div className={`num text-[28px] leading-[1.1] font-medium tracking-[-0.01em] ${color}`}>{value}</div>
      <div className="flex items-center gap-1 text-sm text-steel">{label}{tip && <InfoTip>{tip}</InfoTip>}</div>
      {sub && <div className="num text-xs text-steel">{sub}</div>}
    </div>
  );
}

export function Segmented<T extends string>({ label, value, options, onChange, disabled }:
  { label: string; value: T; options: { value: T; label: string; disabled?: boolean; title?: string }[];
    onChange: (v: T) => void; disabled?: boolean }) {
  const id = useId();
  return (
    <div className="flex min-w-0 max-w-full flex-col gap-1.5">
      <span id={id} className="text-xs font-medium text-steel">{label}</span>
      <div role="group" aria-labelledby={id} className="inline-flex max-w-full overflow-x-auto rounded-ui border border-line bg-card">
        {options.map((o) => (
          <button key={o.value} type="button" title={o.title} disabled={disabled || o.disabled}
            aria-pressed={o.value === value} onClick={() => onChange(o.value)}
            className={`num min-h-10 border-r border-line px-3.5 text-sm font-medium whitespace-nowrap last:border-r-0 transition-colors
              disabled:cursor-not-allowed disabled:opacity-45
              ${o.value === value ? "bg-navy text-navy-fg" : "text-ink-2 hover:bg-subtle"}`}>
            {o.label}
          </button>
        ))}
      </div>
    </div>
  );
}

export function SelectField({ label, value, onChange, options, step }:
  { label: string; value: string; onChange: (v: string) => void; options: { value: string; label: string }[]; step?: string }) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-xs font-medium text-steel">{step && <StepDot n={step} />}{label}</label>
      <select id={id} value={value} onChange={(e) => onChange(e.target.value)}
        className="min-h-10 rounded-ui border border-line bg-card px-3 pr-8 text-sm text-ink">
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </div>
  );
}

export function NumberField({ label, value, onChange, suffix, step, min, max, hint }:
  { label: string; value: number; onChange: (v: number) => void; suffix?: string; step?: string;
    min?: number; max?: number; hint?: string }) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-xs font-medium text-steel">{step && <StepDot n={step} />}{label}</label>
      <div className="flex min-h-10 items-center rounded-ui border border-line bg-card pr-3 focus-within:border-seafoam">
        <input id={id} type="number" inputMode="decimal" value={Number.isFinite(value) ? value : ""} min={min} max={max}
          onChange={(e) => onChange(Number(e.target.value))}
          className="num w-full min-w-0 bg-transparent px-3 py-2 text-sm text-ink outline-none" />
        {suffix && <span className="text-sm text-steel">{suffix}</span>}
      </div>
      {hint && <span className="text-xs text-steel">{hint}</span>}
    </div>
  );
}

function StepDot({ n }: { n: string }) {
  return <span className="num mr-1.5 inline-grid h-4 w-4 place-items-center rounded-full bg-navy text-[10px] text-navy-fg">{n}</span>;
}

/** Pill radius is reserved for status badges (DESIGN.md). */
export function Badge({ children, tone = "neutral" }: { children: ReactNode; tone?: "neutral" | "good" | "warn" | "bad" }) {
  const dot = { neutral: "bg-fog", good: "bg-seafoam-600", warn: "bg-orange", bad: "bg-bad" }[tone];
  return (
    <span className="num inline-flex items-center gap-1.5 rounded-full border border-line bg-card px-2.5 py-0.5 text-xs font-medium text-ink-2">
      <span className={`h-1.5 w-1.5 rounded-full ${dot}`} aria-hidden="true" />{children}
    </span>
  );
}

export function InfoTip({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const t = useT();
  return (
    <span className="relative inline-flex">
      <button type="button" aria-label={t.ui.howCalc} aria-describedby={open ? id : undefined}
        onClick={() => setOpen((o) => !o)} onBlur={() => setOpen(false)}
        className="grid h-5 w-5 place-items-center rounded-full text-fog hover:text-ink">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
          <circle cx="12" cy="12" r="9" /><path d="M12 11v6M12 7.5v.5" strokeLinecap="round" />
        </svg>
      </button>
      {open && (
        <span id={id} role="tooltip"
          className="absolute top-6 left-1/2 z-20 w-72 -translate-x-1/2 rounded-ui border border-line bg-card p-3 text-xs leading-relaxed text-ink-2 shadow-sm">
          {children}
        </span>
      )}
    </span>
  );
}

export function Formula({ children }: { children: ReactNode }) {
  return <code className="mt-1 block font-mono text-[11px] text-seafoam">{children}</code>;
}

export function Placeholder({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="rounded-ui border border-dashed border-line bg-subtle p-4">
      <div className="text-sm font-medium text-ink">{title}</div>
      <div className="mt-1 text-sm text-steel">{children}</div>
    </div>
  );
}

export function Details({ summary, children }: { summary: string; children: ReactNode }) {
  return (
    <details className="group rounded-ui border border-line bg-card shadow-sm">
      <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between px-6 text-sm font-medium text-ink">
        {summary}
        <svg className="transition-transform group-open:rotate-180" width="16" height="16" viewBox="0 0 24 24" fill="none"
          stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="m6 9 6 6 6-6" /></svg>
      </summary>
      <div className="details-body border-t border-line p-6">{children}</div>
    </details>
  );
}

/** Skeleton placeholder while the first data arrive (later refreshes keep the old view, dimmed). */
export function Loading({ rows = 3 }: { rows?: number }) {
  const t = useT();
  return (
    <div role="status" aria-live="polite" className="flex flex-col gap-3 py-2">
      <span className="sr-only">{t.ui.loading}</span>
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="skeleton h-4 rounded-ui" style={{ width: `${92 - i * 17}%` }} />))}
      <div className="skeleton h-40 rounded-ui" />
    </div>
  );
}

/** Keeps the previous content visible (dimmed) while new numbers load, instead of flashing a loader. */
export function Fade({ busy, children, className = "" }: { busy: boolean; children: ReactNode; className?: string }) {
  return <div className={`transition-opacity duration-300 ${busy ? "opacity-50" : "opacity-100"} ${className}`} aria-busy={busy}>{children}</div>;
}

export function SectionTitle({ title, lead, right }: { title: string; lead?: ReactNode; right?: ReactNode }) {
  return (
    <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
      <div className="max-w-2xl">
        <h2 className="text-[20px] leading-tight font-medium">{title}</h2>
        {lead && <p className="mt-1 text-sm text-steel">{lead}</p>}
      </div>
      {right}
    </div>
  );
}

export function ErrorBox({ error }: { error: unknown }) {
  const t = useT();
  return (
    <div role="alert" className="rounded-ui border border-bad/40 bg-card p-4 text-sm text-bad">
      {t.ui.couldNotLoad} {error instanceof Error ? error.message : String(error)}
    </div>
  );
}

export function Table({ head, rows, align }: { head: ReactNode[]; rows: ReactNode[][]; align?: ("l" | "r")[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="num w-full border-collapse text-sm">
        <thead>
          <tr>{head.map((h, i) => (
            <th key={i} scope="col" className={`border-b border-line px-3 py-2 text-xs font-medium whitespace-nowrap text-steel
              ${(align?.[i] ?? (i ? "r" : "l")) === "r" ? "text-right" : "text-left"}`}>{h}</th>))}</tr>
        </thead>
        <tbody>
          {rows.map((r, j) => (
            <tr key={j} className="border-b border-line/60 last:border-0">
              {r.map((c, i) => (
                <td key={i} className={`px-3 py-2.5 whitespace-nowrap text-ink-2
                  ${(align?.[i] ?? (i ? "r" : "l")) === "r" ? "text-right" : "text-left"}`}>{c}</td>))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
