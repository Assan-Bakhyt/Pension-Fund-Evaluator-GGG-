import { useId, useState, type ReactNode } from "react";
import { useT } from "../i18n";

/** Button styles of the redesign (docs/DESIGN_SPEC.md): pill shapes; lime = the main action of a screen. */
export const btn = {
  cta: "lift group inline-flex min-h-12 items-center justify-center gap-2 rounded-full bg-lime px-7 text-[16px] font-bold text-lime-ink no-underline hover:brightness-[1.03] disabled:cursor-not-allowed disabled:opacity-45",
  dark: "lift group inline-flex min-h-12 items-center justify-center gap-2 rounded-full bg-navy px-7 text-[16px] font-bold text-navy-fg no-underline disabled:cursor-not-allowed disabled:opacity-45",
  outline: "lift group inline-flex min-h-12 items-center justify-center gap-2 rounded-full border-[1.5px] border-ink bg-card px-6 text-[15px] font-semibold text-ink no-underline hover:bg-subtle disabled:cursor-not-allowed disabled:opacity-45",
  ghost: "group inline-flex min-h-11 items-center gap-1.5 rounded-full px-2 text-[15px] font-semibold text-ink-2 no-underline transition-colors hover:text-ink disabled:invisible",
};

/** A label whose trailing "→" (or leading "←") moves on hover (motion, DECISIONS #66). Text only, no logic. */
export function Arrowed({ children }: { children: string }) {
  if (children.endsWith("→")) return <>{children.slice(0, -1).trimEnd()}{" "}<span aria-hidden="true" className="nudge">→</span></>;
  if (children.startsWith("←")) return <><span aria-hidden="true" className="nudge nudge-back">←</span>{" "}{children.slice(1).trimStart()}</>;
  return <>{children}</>;
}

export function Card({ children, className = "", as: Tag = "section" }:
  { children: ReactNode; className?: string; as?: "section" | "article" | "div" | "figure" }) {
  return <Tag className={`rounded-[var(--radius-card)] border border-line bg-card p-6 shadow-soft sm:p-7 ${className}`}>{children}</Tag>;
}

/** The dark navy surface of a screen: its main conclusion (was the orange card before the redesign). */
export function AccentCard({ label, children, plain = false }: { label: string; children: ReactNode; plain?: boolean }) {
  return (
    <section className="rounded-[var(--radius-card)] border border-transparent bg-hero p-6 text-hero-fg shadow-soft dark:border-line sm:p-7" aria-label={label}>
      <div className="mb-2 text-[13px] font-semibold tracking-[0.06em] text-lime uppercase">{label}</div>
      <div className={`text-[18px] leading-[1.5] ${plain ? "font-normal [&_.num]:font-bold" : "font-medium"}`}>{children}</div>
    </section>
  );
}

export function PageHeader({ eyebrow, title, lead, right }:
  { eyebrow: string; title: string; lead?: ReactNode; right?: ReactNode }) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-3xl">
        <div className="inline-flex items-center gap-2 rounded-full bg-subtle px-3 py-1.5 text-[13px] font-medium text-ink-2">
          <span className="h-2 w-2 rounded-full bg-good" aria-hidden="true" />{eyebrow}</div>
        <h1 className="display mt-4 text-[34px] leading-[1.05] sm:text-[46px]">{title}</h1>
        {lead && <p className="mt-3 text-[17px] leading-relaxed text-ink-2">{lead}</p>}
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
      <div role="group" aria-labelledby={id} className="inline-flex max-w-full gap-1 self-start overflow-x-auto rounded-[14px] bg-subtle p-1">
        {options.map((o) => (
          <button key={o.value} type="button" title={o.title} disabled={disabled || o.disabled}
            aria-pressed={o.value === value} onClick={() => onChange(o.value)}
            className={`num min-h-10 rounded-[10px] px-4 text-[15px] font-semibold whitespace-nowrap transition active:scale-95
              disabled:cursor-not-allowed disabled:opacity-45
              ${o.value === value ? "bg-card text-ink shadow-[0_1px_3px_rgba(14,26,51,.12)] dark:shadow-none dark:ring-1 dark:ring-line" : "text-ink-2 hover:text-ink"}`}>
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
        className="min-h-12 rounded-ui border border-line bg-card px-3 pr-8 text-base text-ink">
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </div>
  );
}

/** "3000000" -> "3 000 000" while typing (digits only; the value itself stays a number). */
const groupDigits = (v: number) => (Number.isFinite(v) ? Math.round(v).toLocaleString("en-US").replace(/,/g, " ") : "");

export function NumberField({ label, value, onChange, suffix, step, min, max, hint, help, money = false, error, placeholder, big = false }:
  { label: string; value: number | null; onChange: (v: number) => void; suffix?: string; step?: string;
    min?: number; max?: number; hint?: string; help?: ReactNode; money?: boolean; error?: string | null; placeholder?: string;
    big?: boolean }) {
  const text = big ? "text-[26px] font-bold px-4 py-3" : "text-base px-3 py-2";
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
      <div className={`flex ${big ? "min-h-16 rounded-[14px] pr-4" : "min-h-12 rounded-ui pr-3"} items-center bg-card focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-seafoam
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
            className={`num w-full min-w-0 bg-transparent ${text} text-ink outline-none focus-visible:outline-none`} />
        ) : (
          <input id={id} type="number" inputMode="decimal" value={value != null && Number.isFinite(value) ? value : ""} min={min} max={max}
            placeholder={placeholder} aria-invalid={!!error} aria-describedby={error ? errId : undefined}
            onChange={(e) => onChange(Number(e.target.value))}
            className={`num w-full min-w-0 bg-transparent ${text} text-ink outline-none focus-visible:outline-none`} />
        )}
        {suffix && <span className={big ? "text-[22px] font-bold text-ink" : "text-sm text-steel"}>{suffix}</span>}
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
  return <span className="num mr-1.5 inline-grid h-4 w-4 place-items-center rounded-full bg-navy text-[10px] text-lime">{n}</span>;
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

/** Shared tooltip: a dark plate with 1–2 plain sentences, opened by hover, keyboard focus or a tap. */
function Tip({ children, label, trigger }: { children: ReactNode; label: string; trigger: (open: boolean) => ReactNode }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  return (
    <span className="relative inline-flex align-middle" onMouseEnter={() => setOpen(true)} onMouseLeave={() => setOpen(false)}>
      <button type="button" aria-label={label} aria-expanded={open} aria-describedby={open ? id : undefined}
        onClick={() => setOpen((o) => !o)} onFocus={() => setOpen(true)} onBlur={() => setOpen(false)}
        onKeyDown={(e) => { if (e.key === "Escape") setOpen(false); }}
        className="grid place-items-center rounded-full">{trigger(open)}</button>
      {open && (
        <span id={id} role="tooltip"
          className="tip-in absolute bottom-[calc(100%+10px)] left-1/2 z-40 w-[270px] max-w-[78vw] -translate-x-1/2 rounded-[12px] border border-white/10 bg-[#0e1a33] px-3.5 py-3 text-left text-[13px] font-normal normal-case leading-[1.5] tracking-normal whitespace-normal text-white shadow-lift">
          {children}
        </span>
      )}
    </span>
  );
}

export function InfoTip({ children }: { children: ReactNode }) {
  const t = useT();
  return <Tip label={t.ui.howCalc} trigger={() => (
    <span className="grid h-6 w-6 place-items-center rounded-full text-steel hover:text-ink">
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
        <circle cx="12" cy="12" r="9" /><path d="M12 11v6M12 7.5v.5" strokeLinecap="round" />
      </svg></span>)}>{children}</Tip>;
}

/** "?" next to a word or a number: a short plain-language explanation (hover, focus or tap). */
export function HelpTip({ children, label }: { children: ReactNode; label?: string }) {
  const t = useT();
  return <Tip label={label ?? t.ux.help} trigger={(open) => (
    <span className={`grid h-[22px] w-[22px] place-items-center rounded-full border text-[12px] font-semibold leading-none transition
      ${open ? "scale-110 border-ink bg-ink text-card" : "border-fog bg-card text-ink-2 hover:scale-110 hover:border-ink hover:text-ink"}`}>?</span>)}>{children}</Tip>;
}

/** "This is a possible variant, not a promise" (DESIGN_SPEC §5): on the home page, the result and "Choose yourself". */
export function Disclaimer({ short = false }: { short?: boolean }) {
  const d = useT().ds;
  return (
    <aside className="print-break flex items-start gap-3.5 rounded-[18px] border border-note-line bg-note px-5 py-4 text-note-ink sm:px-6">
      <svg className="mt-0.5 shrink-0" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
        <circle cx="12" cy="12" r="9" /><path d="M12 8v5M12 16.5v.5" /></svg>
      <div className="flex flex-col gap-1 text-[14px] leading-[1.6]">
        <b className="text-[15px] font-semibold">{short ? d.warnShortTitle : d.warnTitle}</b>
        <span>{short ? d.warnShort : d.warn}</span>
      </div>
    </aside>);
}

/** Numbered step of the page path: 1 → 2 → Result. */
export function StepTitle({ n, title, lead, help, right }:
  { n: string; title: string; lead?: ReactNode; help?: ReactNode; right?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div className="min-w-0 max-w-2xl">
        <h2 className="flex items-center gap-2.5 text-[21px] leading-tight font-bold">
          <span className="num grid h-8 w-8 shrink-0 place-items-center rounded-full bg-navy text-sm font-bold text-lime">{n}</span>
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
    <section className="rounded-[var(--radius-card)] border border-transparent bg-hero p-6 text-hero-fg shadow-soft dark:border-line sm:p-8" aria-label={label}>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div className="text-[13px] font-semibold tracking-[0.06em] text-lime uppercase">{label}</div>
        {action}
      </div>
      <dl className="grid gap-5 sm:grid-cols-3 sm:items-end">
        {items.map((it) => (
          <div key={it.label} className={`flex flex-col-reverse gap-1 ${it.strong ? "max-sm:order-first" : ""}`}>
            <dt className={`${it.strong ? "text-[16px] font-semibold text-hero-fg" : "text-[15px] font-medium text-hero-muted"}`}>{it.label}</dt>
            <dd className={`num m-0 leading-tight ${it.strong ? "display text-[46px] text-lime" : "text-[26px] font-bold"}`}>{it.value}</dd>
          </div>))}
      </dl>
      {children && <div className="mt-5 text-[16px] leading-relaxed font-medium text-hero-fg/95">{children}</div>}
    </section>
  );
}

/** Everything a beginner does not need, folded below the main path ("Progressive disclosure"). */
export function Advanced({ summary, children }: { summary: string; children: ReactNode }) {
  return (
    <details className="group">
      <summary className="lift-sm flex min-h-14 cursor-pointer list-none items-center justify-between gap-3 rounded-[var(--radius-card)] border border-line bg-card px-6 text-[16px] font-bold text-ink shadow-soft hover:border-steel [&::-webkit-details-marker]:hidden">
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
    <details className="group rounded-[var(--radius-card)] border border-line bg-card shadow-soft">
      <summary className="flex min-h-14 cursor-pointer list-none items-center justify-between px-6 text-[15px] font-semibold text-ink">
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
