import { api, type CompFund } from "../api";
import { Card, Details, ErrorBox, Loading, PageHeader, Placeholder, Table } from "../components/ui";
import { day, kztShort, pct } from "../format";
import { useNames, useT } from "../i18n";
import { useAsync, useChoices } from "../state";
import { useTheme } from "../theme";

/** Dark text on light segments, white on dark ones (layout only: relative luminance of the segment colour). */
function inkOn(hex: string) {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.35 ? "#111a4a" : "#ffffff";
}

function StackedBar({ parts, colors, label }: { parts: { label: string; share: number }[]; colors: string[]; label: string }) {
  return (
    <div className="flex h-8 w-full overflow-hidden rounded-ui bg-subtle" role="img"
      aria-label={`${label}: ${parts.map((p) => `${p.label} ${pct(p.share, 1)}`).join(", ")}`}>
      {parts.map((p, i) => p.share > 0 && (
        <div key={p.label} title={`${p.label}: ${pct(p.share, 1)}`}
          style={{ width: `${p.share * 100}%`, background: colors[i % colors.length], color: inkOn(colors[i % colors.length]) }}
          className="num flex h-full items-center justify-center overflow-hidden border-r border-card/70 text-xs font-semibold last:border-r-0">
          {p.share >= 0.08 ? pct(p.share, 0) : ""}
        </div>
      ))}
    </div>
  );
}

function FundRow({ f, name, colors }: { f: CompFund; name: string; colors: string[] }) {
  const t = useT();
  if (f.missing) {
    return <Placeholder title={name}>{t.comp.missing(f.missing)}</Placeholder>;
  }
  const currency = (f.currency ?? []).filter((c) => c.share >= 0.005);
  return (
    <div className="flex flex-col gap-3 border-b border-line pb-6 last:border-0 last:pb-0">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="text-[18px] font-medium">{name}</h3>
        <span className="num text-sm text-steel">{t.comp.assets(kztShort(f.total_kzt))} · {t.common.asOf(day(f.as_of))}</span>
      </div>
      <StackedBar label={t.comp.byClass(name)} colors={colors}
        parts={(f.classes ?? []).map((c) => ({ label: t.common.classes[c.id] ?? c.label, share: c.share }))} />
      <div className="flex flex-col gap-1.5">
        <div className="flex flex-wrap items-baseline justify-between gap-2 text-sm">
          <span className="text-steel">{t.comp.currency}</span>
          <span className="num font-medium text-ink-2">{currency.map((c) => `${c.code} ${pct(c.share, 0)}`).join(" · ")}</span>
        </div>
        {/* Currency is a different question from asset classes: neutral ink / grey, aligned with the bar above */}
        <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-line" role="img"
          aria-label={`${t.comp.currency}: ${currency.map((c) => `${c.code} ${pct(c.share, 1)}`).join(", ")}`}>
          {(f.currency ?? []).map((c) => (
            <div key={c.code} title={`${c.code}: ${pct(c.share, 1)}`} style={{ width: `${c.share * 100}%` }}
              className={`h-full ${c.code === "KZT" ? "bg-ink" : "bg-fog"} border-r border-card/70 last:border-r-0`} />))}
        </div>
      </div>
    </div>
  );
}

export default function Composition() {
  const { colors } = useTheme();
  const { meta } = useChoices();
  const t = useT();
  const names = useNames();
  const q = useAsync(api.composition, []);
  const d = q.data;
  const order = [meta.benchmark.key, ...meta.managers.map((m) => m.key)];
  const nameOf = (k: string) => names[k] ?? d?.funds[k]?.label ?? k;

  return (
    <>
      <PageHeader eyebrow={t.comp.eyebrow} title={t.comp.title} lead={t.comp.lead} />
      {q.error ? <ErrorBox error={q.error} /> : !d ? <Loading /> : (
        <>
          <Card className="flex flex-col gap-6">
            <div className="flex flex-col gap-3 rounded-ui bg-subtle px-4 py-3">
              <ul className="grid gap-x-6 gap-y-2 text-sm text-ink-2 sm:grid-cols-2" aria-label={t.comp.classesAria}>
                {d.classes.map((c, i) => (
                  <li key={c.id} className="flex items-center gap-2">
                    <span className="h-3.5 w-3.5 shrink-0 rounded-[3px]" style={{ background: colors.classes[i] }} aria-hidden="true" />{t.common.classes[c.id] ?? c.label}
                  </li>))}
              </ul>
              <p className="flex items-start gap-2 text-sm text-ink-2">
                <span className="flex shrink-0 items-center gap-1 pt-1" aria-hidden="true">
                  <span className="h-2.5 w-5 rounded-l-full bg-ink" /><span className="h-2.5 w-3 rounded-r-full bg-fog" /></span>
                {t.comp.fxNote}
              </p>
            </div>
            {order.map((k) => d.funds[k] && <FundRow key={k} f={d.funds[k]} name={nameOf(k)} colors={colors.classes} />)}
          </Card>

          <Details summary={t.comp.details}>
            <div className="grid gap-8 lg:grid-cols-2">
              {order.map((k) => {
                const f = d.funds[k];
                if (!f || f.missing) return null;
                return (
                  <div key={k}>
                    <h3 className="mb-2 text-sm font-medium">{nameOf(k)} <span className="text-steel">· {f.portfolio}</span></h3>
                    <Table head={t.comp.head} align={["l", "l", "r"]}
                      rows={(f.categories ?? []).map((c) => [c.name, t.common.classes[c.class] ?? d.classes.find((x) => x.id === c.class)?.label ?? c.class, pct(c.share, 1)])} />
                    <p className="mt-2 text-xs text-steel">{t.comp.files(f.files?.join(", ") ?? "", day(f.pull_date), !!f.totals_match)}</p>
                  </div>);
              })}
            </div>
          </Details>
          <p className="text-sm text-steel">{t.comp.source}</p>
        </>
      )}
    </>
  );
}
