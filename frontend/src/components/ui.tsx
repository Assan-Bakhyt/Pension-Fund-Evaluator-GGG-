import { useId, useState, type ReactNode } from "react";
import { useT } from "../i18n";

export function Card({ children, className = "", as: Tag = "section" }:
  { children: ReactNode; className?: string; as?: "section" | "article" | "div" | "figure" }) {
  return <Tag className={`rounded-ui border border-line bg-card p-6 shadow-sm ${className}`}>{children}</Tag>;
}

/** The ONE Signal Orange surface of a screen: its main conclusion. */
export function AccentCard({ label, children, plain = false }: { label: string; children: ReactNode; plain?: boolean }) {
  return (
    <section className="rounded-ui bg-orange-strong p-5 text-white shadow-sm sm:p-6" aria-label={label}>
      <div className="mb-2 text-[15px] font-semibold text-white">{label}</div>
      <div className={`text-[18px] leading-[1.5] ${plain ? "font-normal [&_.num]:font-bold" : "font-medium"}`}>{children}</div>
    </section>
  );
}

export function PageHeader({ eyebrow, title, lead, right }:
  { eyebrow: string; title: string; lead?: ReactNode; right?: ReactNode }) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-3xl">
        <div className="text-sm font-medium text-steel">{eyebrow}</div>
        <h1 className="mt-1 text-[28px] leading-[1.15] font-semibold sm:text-[34px]">{title}</h1>
        {lead && <p className="mt-3 text-[16px] leading-relaxed text-ink-2">{lead}</p>}
      </div>
      {right}
    </header>
  );
}

export function Stat({ label, value, sub, tone = "ink", tip }:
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
      <span id={id} className="text-sm font-medium text-steel">{label}</span>
      <div role="group" aria-labelledby={id} className="inline-flex max-w-full overflow-x-auto rounded-ui border border-line bg-card">
        {options.map((o) => (
          <button key={o.value} type="button" title={o.title} disabled={disabled || o.disabled}
            aria-pressed={o.value === value} onClick={() => onChange(o.value)}
            className={`num min-h-10 border-r border-line px-3.5 text-sm font-medium whitespace-nowrap last:border-r-0 transition-colors
              disabled:cursor-not-allowed disabled:opacity-45
              ${o.value === value ? "bg-subtle font-semibold text-ink shadow-[inset_0_-2px_0_var(--c-ink)]" : "text-ink-2 hover:bg-subtle"}`}>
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
      <label htmlFor={id} className="text-sm font-medium text-steel">{step && <StepDot n={step} />}{label}</label>
      <select id={id} value={value} onChange={(e) => onChange(e.target.value)}
        className="min-h-11 rounded-ui border border-line bg-card px-3 pr-8 text-base text-ink">
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </div>
  );
}

/** "3000000" -> "3 000 000" while typing (digits only; the value itself stays a number). */
const groupDigits = (v: number) => (Number.isFinite(v) ? Math.round(v).toLocaleString("en-US").replace(/,/g, " ") : "");

export function NumberField({ label, value, onChange, suffix, step, min, max, hint, help, money = false, error, placeholder }:
  { label: string; value: number | null; onChange: (v: number) => void; suffix?: string; step?: string;
    min?: number; max?: number; hint?: string; help?: ReactNode; money?: boolean; error?: string | null; placeholder?: string }) {
  const id = useId();
  const errId = `${id}-err`;
  // While typing, the money field shows what was typed (it may be empty); on blur it shows the value again.
  const [draft, setDraft] = useState<string | null>(null);
  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-center gap-1.5">
        <label htmlFor={id} className="text-sm font-medium text-steel">{step && <StepDot n={step} />}{label}</label>
        {help && <HelpTip>{help}</HelpTip>}
      </div>
      <div className={`flex min-h-11 items-center rounded-ui bg-card pr-3 focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-seafoam
        ${error ? "border-2 border-bad" : "border border-line"}`}>
        {money ? (
          <input id={id} type="text" inputMode="numeric" autoComplete="off" value={draft ?? (value == null ? "" : groupDigits(value))}
            placeholder={placeholder} aria-invalid={!!error} aria-describedby={error ? errId : undefined}
            onChange={(e) => {
              const d = e.target.value.replace(/\D/g, "").replace(/^0+(?=\d)/, "");
              setDraft(d === "" ? "" : groupDigits(Number(d)));
              onChange(d === "" ? 0 : Number(d));
            }}
            onBlur={() => setDraft(null)}
            className="num w-full min-w-0 bg-transparent px-3 py-2 text-base text-ink outline-none focus-visible:outline-none" />
        ) : (
          <input id={id} type="number" inputMode="decimal" value={value != null && Number.isFinite(value) ? value : ""} min={min} max={max}
            placeholder={placeholder} aria-invalid={!!error} aria-describedby={error ? errId : undefined}
            onChange={(e) => onChange(Number(e.target.value))}
            className="num w-full min-w-0 bg-transparent px-3 py-2 text-base text-ink outline-none focus-visible:outline-none" />
        )}
        {suffix && <span className="text-sm text-steel">{suffix}</span>}
      </div>
      {error ? <FieldError id={errId}>{error}</FieldError> : hint && <span className="text-xs text-steel">{hint}</span>}
    </div>
  );
}

/** A field's error, right under it: red text with an icon, announced to screen readers. */
export function FieldError({ id, children }: { id?: string; children: ReactNode }) {
  return (
    <span id={id} role="alert" className="flex items-start gap-1.5 text-sm font-medium text-bad">
      <svg className="mt-0.5 shrink-0" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
        <circle cx="12" cy="12" r="9" /><path d="M12 7.5v5.5M12 16.5v.5" strokeLinecap="round" /></svg>
      {children}
    </span>);
}

/** Slider with a thick track filled up to the thumb (styles: .range in index.css). */
export function Range({ value, min = 0, max = 1, step, onChange, disabled, id, label, className = "" }:
  { value: number; min?: number; max?: number; step: number; onChange: (v: number) => void; disabled?: boolean;
    id?: string; label?: string; className?: string }) {
  const fill = max > min ? ((value - min) / (max - min)) * 100 : 0;
  return <input id={id} type="range" min={min} max={max} step={step} value={value} disabled={disabled} aria-label={label}
    onChange={(e) => onChange(Number(e.target.value))} className={`range ${className}`}
    style={{ ["--fill" as string]: `${fill}%` }} />;
}

/** A neutral note next to a page title (e.g. "Hypothetical calculation"): grey border, an info icon, no capitals. */
export function NoteChip({ children }: { children: ReactNode }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-ui border border-line bg-card px-3 py-1.5 text-sm text-steel">
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
        <circle cx="12" cy="12" r="9" /><path d="M12 11v6M12 7.5v.5" strokeLinecap="round" /></svg>
      {children}
    </span>);
}

/** Chevron used by every fold-out block (one style everywhere). */
export function Chevron() {
  return <svg className="shrink-0 transition-transform group-open:rotate-180" width="18" height="18" viewBox="0 0 24 24" fill="none"
    stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="m6 9 6 6 6-6" /></svg>;
}

/** A light fold-out inside a card: the whole row is clickable, chevron on the right. */
export function Fold({ summary, children, className = "", open }: { summary: ReactNode; children: ReactNode; className?: string; open?: boolean }) {
  return (
    <details className={`group rounded-ui bg-subtle ${className}`} open={open}>
      <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-3 px-4 text-sm font-medium text-ink [&::-webkit-details-marker]:hidden">
        <span className="min-w-0">{summary}</span><Chevron />
      </summary>
      <div className="px-4 pt-1 pb-4">{children}</div>
    </details>);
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
        className="grid h-6 w-6 place-items-center rounded-full text-steel hover:text-ink">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
          <circle cx="12" cy="12" r="9" /><path d="M12 11v6M12 7.5v.5" strokeLinecap="round" />
        </svg>
      </button>
      {open && (
        <span id={id} role="tooltip"
          className="absolute top-7 left-1/2 z-20 w-72 max-w-[80vw] -translate-x-1/2 rounded-ui border border-line bg-card p-3 text-sm leading-relaxed text-ink-2 shadow-md">
          {children}
        </span>
      )}
    </span>
  );
}

/** "?" next to a word: a short plain-language explanation, opened by a tap or click (not by hover only). */
export function HelpTip({ children, label }: { children: ReactNode; label?: string }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const t = useT();
  return (
    <span className="relative inline-flex align-middle">
      <button type="button" aria-label={label ?? t.ux.help} aria-expanded={open} aria-describedby={open ? id : undefined}
        onClick={() => setOpen((o) => !o)} onBlur={() => setOpen(false)}
        className={`grid h-6 w-6 place-items-center rounded-full border text-xs font-semibold leading-none transition-colors
          ${open ? "border-ink bg-ink text-card" : "border-fog text-steel hover:border-ink hover:text-ink"}`}>?</button>
      {open && (
        <span id={id} role="tooltip"
          className="absolute top-7 left-1/2 z-20 w-72 max-w-[80vw] -translate-x-1/2 rounded-ui border border-line bg-card p-3 text-left text-sm font-normal normal-case leading-relaxed tracking-normal text-ink-2 shadow-md">
          {children}
        </span>
      )}
    </span>
  );
}

/** Numbered step of the page path: 1 → 2 → Result. */
export function StepTitle({ n, title, lead, help, right }:
  { n: string; title: string; lead?: ReactNode; help?: ReactNode; right?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div className="min-w-0 max-w-2xl">
        <h2 className="flex items-center gap-2.5 text-[20px] leading-tight font-medium">
          <span className="num grid h-7 w-7 shrink-0 place-items-center rounded-full border-2 border-ink text-sm font-semibold text-ink">{n}</span>
          {title}{help && <HelpTip>{help}</HelpTip>}
        </h2>
        {lead && <p className="mt-1.5 text-[15px] text-steel">{lead}</p>}
      </div>
      {right}
    </div>
  );
}

/** The screen's main conclusion as big tenge amounts (the one orange surface, like AccentCard). */
export function ResultHero({ label, items, children, action }:
  { label: string; items: { label: string; value: string; strong?: boolean }[]; children?: ReactNode; action?: ReactNode }) {
  return (
    <section className="rounded-ui bg-orange-strong p-5 text-white shadow-sm sm:p-6" aria-label={label}>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="text-[15px] font-semibold text-white">{label}</div>
        {action}
      </div>
      <dl className="grid gap-5 sm:grid-cols-3 sm:items-end">
        {items.map((it) => (
          <div key={it.label} className={`flex flex-col-reverse gap-1 ${it.strong ? "max-sm:order-first" : ""}`}>
            <dt className={`text-white ${it.strong ? "text-[17px] font-semibold" : "text-[15px] font-medium"}`}>{it.label}</dt>
            <dd className={`num m-0 leading-tight ${it.strong ? "text-[44px] font-bold tracking-[-0.02em]" : "text-[24px] font-semibold"}`}>{it.value}</dd>
          </div>))}
      </dl>
      {children && <div className="mt-4 text-[16px] leading-relaxed font-medium">{children}</div>}
    </section>
  );
}

/** Everything a beginner does not need, folded below the main path ("Progressive disclosure"). */
export function Advanced({ summary, children }: { summary: string; children: ReactNode }) {
  return (
    <details className="group">
      <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between gap-3 rounded-ui border border-line bg-card px-6 text-sm font-medium text-ink shadow-sm [&::-webkit-details-marker]:hidden">
        {summary}<Chevron />
      </summary>
      <div className="mt-6 flex flex-col gap-8">{children}</div>
    </details>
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
        {summary}<Chevron />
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
