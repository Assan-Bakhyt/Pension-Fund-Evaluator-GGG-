import { api, type CompFund } from "../api";
import { Badge, Card, Details, ErrorBox, Loading, PageHeader, Placeholder, Table } from "../components/ui";
import { kztShort, pct } from "../format";
import { useNames, useT } from "../i18n";
import { useAsync, useChoices } from "../state";
import { useTheme } from "../theme";

function StackedBar({ parts, colors, label }: { parts: { label: string; share: number }[]; colors: string[]; label: string }) {
  return (
    <div className="flex h-7 w-full overflow-hidden rounded-ui bg-subtle" role="img"
      aria-label={`${label}: ${parts.map((p) => `${p.label} ${pct(p.share, 1)}`).join(", ")}`}>
      {parts.map((p, i) => p.share > 0 && (
        <div key={p.label} title={`${p.label}: ${pct(p.share, 1)}`} style={{ width: `${p.share * 100}%`, background: colors[i % colors.length] }}
          className="h-full border-r border-card/70 last:border-r-0" />
      ))}
    </div>
  );
}

function FundRow({ f, name, colors }: { f: CompFund; name: string; colors: string[] }) {
  const t = useT();
  if (f.missing) {
    return <Placeholder title={name}>{t.comp.missing(f.missing)}</Placeholder>;
  }
  const foreign = f.foreign_share ?? 0;
  return (
    <div className="flex flex-col gap-2.5 border-b border-line pb-6 last:border-0 last:pb-0">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="text-[18px] font-medium">{name}</h3>
        <div className="flex flex-wrap items-center gap-2">
          <Badge>{t.common.asOf(f.as_of ?? "")}</Badge>
          <span className="num text-xs text-steel">{t.comp.assets(kztShort(f.total_kzt))}</span>
        </div>
      </div>
      <StackedBar label={t.comp.byClass(name)} colors={colors}
        parts={(f.classes ?? []).map((c) => ({ label: t.common.classes[c.id] ?? c.label, share: c.share }))} />
      <div className="flex items-center gap-3">
        <span className="w-24 shrink-0 text-xs text-steel">{t.comp.currency}</span>
        <div className="flex h-3 flex-1 overflow-hidden rounded-ui bg-subtle" role="img"
          aria-label={`${t.comp.currency}: ${(f.currency ?? []).map((c) => `${c.code} ${pct(c.share, 1)}`).join(", ")}`}>
          {(f.currency ?? []).map((c, i) => (
            <div key={c.code} title={`${c.code}: ${pct(c.share, 1)}`} style={{ width: `${c.share * 100}%`,
              background: c.code === "KZT" ? colors[0] : colors[3 + (i % 2)] }} className="h-full" />))}
        </div>
        <span className="num w-44 shrink-0 text-right text-xs text-ink-2">
          {(f.currency ?? []).filter((c) => c.share >= 0.005).map((c) => `${c.code} ${pct(c.share, 0)}`).join(" · ")}
        </span>
      </div>
      <p className="text-sm text-ink-2">{t.comp.foreign(pct(foreign, 0), foreign >= 0.05)}</p>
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
            <ul className="flex flex-wrap gap-x-5 gap-y-2 text-xs text-ink-2" aria-label={t.comp.classesAria}>
              {d.classes.map((c, i) => (
                <li key={c.id} className="flex items-center gap-2">
                  <span className="h-3 w-3 rounded-[3px]" style={{ background: colors.classes[i] }} aria-hidden="true" />{t.common.classes[c.id] ?? c.label}
                </li>))}
            </ul>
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
                    <p className="mt-2 text-xs text-steel">{t.comp.files(f.files?.join(", ") ?? "", f.pull_date ?? "", !!f.totals_match)}</p>
                  </div>);
              })}
            </div>
          </Details>
          <p className="text-xs text-steel">{t.comp.source}</p>
        </>
      )}
    </>
  );
}
