import type { Meta } from "../api";
import { Card, Details, PageHeader, Table } from "../components/ui";
import { day, month } from "../format";
import { useNames, useT } from "../i18n";
import { useChoices } from "../state";

// "About the data": the GA1 honesty panel in plain words first; files and formulas folded away for checkers.
export default function DataPage() {
  const { meta } = useChoices();
  const t = useT();
  const names = useNames();
  const join = meta.join as { common_first_month: string; common_last_month: string; common_months: number };
  const w = meta.window_dates[meta.default_window];
  const enpf = (s: Meta["sources"][number]) => s.source.includes("invest.enpf.kz");
  // Source rows are translated by their key; an unknown key keeps the backend's own wording.
  const label = (s: Meta["sources"][number]) =>
    s.key === "CPI" ? t.data.cpi : s.key === "RF" ? t.data.rf : enpf(s) ? t.data.uv(names[s.key] ?? s.label) : s.label;
  const source = (s: Meta["sources"][number]) =>
    s.key === "CPI" ? t.data.srcCpi : s.key === "RF" ? t.data.srcRf : enpf(s) ? t.data.srcEnpf : s.source;
  return (
    <>
      <PageHeader eyebrow={t.data.eyebrow} title={t.data.title} lead={t.data.lead} />

      <Card>
        <h2 className="mb-4 text-[20px] font-medium">{t.data.honestyTitle}</h2>
        <dl className="grid gap-x-8 text-[15px] md:grid-cols-[180px_minmax(0,1fr)]">
          {t.data.hp(meta.pull_dates.map(day).join(", "), month(w.start), month(w.end)).map(([k, v]) => (
            <div key={k} className="contents">
              <dt className="border-line pt-3 font-medium text-ink md:border-b md:pb-3">{k}</dt>
              <dd className="m-0 border-b border-line pt-1 pb-3 text-ink-2 md:pt-3">{v}</dd>
            </div>))}
        </dl>
      </Card>

      <Card>
        <h2 className="mb-2 text-[20px] font-medium">{t.data.limits}</h2>
        <ul className="list-disc space-y-1.5 pl-5 text-[15px] text-ink-2">
          {t.data.l.map((x) => <li key={x}>{x}</li>)}
        </ul>
      </Card>

      <Details summary={t.data.filesDetails}>
        <Table head={t.data.head} align={["l", "l", "l", "l", "l"]}
          rows={meta.sources.map((s) => [label(s), source(s), <code className="font-mono text-xs">{s.file}</code>,
            s.first_date ? `${day(s.first_date)} – ${day(s.last_date)}` : `${month(s.first_month)} – ${month(s.last_month)}`, day(s.pull_date)])} />
        <p className="mt-3 text-xs text-steel">{t.data.compNote}</p>
        <p className="mt-2 text-xs text-steel">{t.data.update} <code className="font-mono text-ink">python scripts/fetch_data.py</code></p>
        <p className="mt-2 text-xs text-steel">{t.data.methodsMore}</p>
        <p className="num mt-2 text-xs text-steel">{t.data.snap(meta.snapshot, meta.pull_dates.map(day).join(", "), meta.trials)}</p>
      </Details>

      <Details summary={t.data.methodsDetails}>
        <ul className="list-disc space-y-1.5 pl-5 text-sm text-ink-2">
          {t.data.c(month(join.common_last_month)).map((x) => <li key={x}>{x}</li>)}
        </ul>
      </Details>
    </>
  );
}
