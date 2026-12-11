import { useState } from "react";
import { api, type EBlock, type RuleLab as RL } from "../api";
import { AccentCard, Badge, Card, Details, ErrorBox, Loading, PageHeader, Placeholder, Segmented, Table } from "../components/ui";
import { month, num, pct } from "../format";
import { useT } from "../i18n";
import { useAsync, useChoices } from "../state";

// Field titles are translated by key; the text the team writes in RULE_CARD.md is shown as written.
// Also used by the Strategy tab for RULE_CARD_ADVISOR.md (`source` names that file).
export function RuleCard({ card, source }: { card: RL["rule_card"]; source?: string }) {
  const t = useT();
  const keys = ["R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8"];
  return (
    <div className="flex flex-col gap-4">
      <span className="text-xs text-steel">{source ?? t.lab.cardSrc}</span>
      <dl className="grid gap-3 md:grid-cols-2">
        {keys.map((k) => {
          const f = card[k];
          const code = k === "R3" || k === "R4" || k === "R5";
          return (
            <div key={k} className={code ? "md:col-span-2" : ""}>
              <dt className="mb-1 flex items-center gap-2 text-xs font-medium text-steel">
                <span className="num font-mono text-ink">{k}</span>{t.common.r[k] ?? f?.title ?? ""}
                {f?.red && <Badge tone="warn">{t.lab.red}</Badge>}
              </dt>
              <dd className="m-0">
                {f?.text ? (
                  code ? <pre className="overflow-x-auto rounded-ui border border-line bg-card p-4 font-mono text-[12px] leading-relaxed text-seafoam whitespace-pre-wrap">{f.text}</pre>
                       : <p className="text-sm whitespace-pre-wrap text-ink-2">{f.text}</p>
                ) : (
                  <div className={`rounded-ui border border-dashed border-line px-3 py-2 text-sm text-steel ${code ? "font-mono text-[12px]" : ""}`}>
                    {f?.red ? t.lab.notWrittenRed : t.lab.notWritten}
                  </div>
                )}
              </dd>
            </div>);
        })}
      </dl>
    </div>
  );
}

function EvidenceBlock({ id, b }: { id: string; b: EBlock }) {
  const t = useT();
  const ok = b.status === "ok";
  return (
    <Card as="article" className={`flex flex-col gap-3${id === "E1" || id === "E4" ? " md:col-span-2" : ""}`}>
      <div className="flex items-center justify-between gap-2">
        <span className="num font-mono text-sm font-medium text-ink">{id}</span>
        <Badge tone={ok ? "good" : "neutral"}>{ok ? t.lab.generated : t.lab.awaiting}</Badge>
      </div>
      <p className="text-sm text-ink-2">{t.common.e[id] ?? b.title}</p>
      {id === "E1" && ok && <E1 b={b} />}
      {id === "E2" && ok && <E2 b={b} />}
      {id === "E3" && ok && <E3 b={b} />}
      {id === "E4" && ok && <E4 b={b} />}
      {id === "E5" && ok && <E5 b={b} />}
      {id === "E6" && ok && <E6 b={b} />}
      {id === "E7" && ok && <E7 b={b} />}
      {id === "E8" && ok && <E8 b={b} />}
    </Card>
  );
}

type Row = Record<string, number | null>;
const p2 = (x: unknown) => (x == null ? "—" : pct(x as number, 2));
const n2 = (x: unknown) => (x == null ? "—" : num(x as number));

/** E1: the headline table, same window for every portfolio (numbers from the API, formatted only). */
function E1({ b }: { b: EBlock }) {
  const ev = useT().lab.ev;
  const c = ev.cols;
  const w = b.window as { start: string; end: string; months: number };
  const others = b.others as Record<string, Row>;
  const rows: [string, Row][] = [["rule", b.rule as Row], ["benchmark", b.benchmark as Row], ["equal", others.equal], ["gmv", others.gmv]];
  const o = b.objectives as { vol_below_benchmark: boolean; real_cagr_nonnegative: boolean };
  return (
    <>
      <p className="text-xs text-steel">{ev.window(w.start, w.end, w.months)}</p>
      <Table head={[c.portfolio, c.vol, c.real, c.mdd, c.sharpe, c.transfers]} align={["l", "r", "r", "r", "r", "r"]}
        rows={rows.map(([k, r]) => [ev.rows[k], p2(r.vol), p2(r.real_cagr), p2(r.mdd), `${n2(r.sharpe)} ± ${n2(r.sharpe_se)}`, String(r.transfers ?? "—")])} />
      <p className="text-xs text-steel">{ev.r8(o.vol_below_benchmark, o.real_cagr_nonnegative)}</p>
    </>
  );
}

function E2({ b }: { b: EBlock }) {
  const ev = useT().lab.ev;
  return <p className="text-sm text-ink">{ev.e2(n2(b.point), n2(b.lo), n2(b.hi), b.zero_inside as boolean | null)}</p>;
}

function E3({ b }: { b: EBlock }) {
  const ev = useT().lab.ev;
  const c = ev.cols;
  const levels = b.levels as Row[];
  return (
    <>
      <Table head={[c.cost, c.vol, c.real, c.adv]} align={["l", "r", "r", "r"]}
        rows={levels.map((r) => [pct(r.c as number, 1), p2(r.vol), p2(r.real_cagr), p2(r.advantage_cagr)])} />
      <p className="text-xs text-steel">{ev.breakEven(p2(b.break_even_cost))}</p>
    </>
  );
}

function E4({ b }: { b: EBlock }) {
  const t = useT();
  const c = t.lab.ev.cols;
  const ws = b.windows as (Row & { window: string; start: string; end: string })[];
  return (
    <Table head={[c.window, c.months, c.volRule, c.volBench, c.sdiff]} align={["l", "r", "r", "r", "r"]}
      rows={ws.map((r) => [`${t.lab.samples[r.window] ?? r.window} (${r.start} – ${r.end})`, String(r.months), p2(r.vol), p2(r.vol_benchmark), n2(r.sharpe_diff)])} />
  );
}

function E5({ b }: { b: EBlock }) {
  const ev = useT().lab.ev;
  const c = ev.cols;
  const vs = b.variants as Record<string, Row>;
  return (
    <>
      <Table head={[c.variant, c.vol, c.real, c.sharpe.split(" ")[0], c.transfers]} align={["l", "r", "r", "r", "r"]}
        rows={Object.entries(vs).map(([k, r]) => [k, p2(r.vol), p2(r.real_cagr), n2(r.sharpe), String(r.transfers ?? "—")])} />
      <p className="text-xs text-steel">{ev.spread(n2(b.spread))}</p>
    </>
  );
}

function E8({ b }: { b: EBlock }) {
  const ev = useT().lab.ev;
  const c = ev.cols;
  const w = b.window as { start: string; end: string; months: number };
  const row = (k: string) => { const r = b[k] as Row; return [ev.rows[k], p2(r.worst_month), p2(r.var)]; };
  return (
    <>
      <p className="text-xs text-steel">{ev.window(w.start, w.end, w.months)}</p>
      <Table head={["", c.worst, c.var]} align={["l", "r", "r"]} rows={[row("rule"), row("benchmark")]} />
    </>
  );
}

function E6({ b }: { b: EBlock }) {
  const t = useT();
  const windows = b.windows as Record<string, [string | null, string | null]>;
  const opened = b.test_opened as string[];
  return (
    <>
      <Table head={t.lab.e6Head} rows={Object.entries(windows).map(([k, [s, e]]) => [t.lab.samples[k] ?? k, s ?? t.lab.notSet, e ?? t.lab.notSet])} />
      <p className="text-xs text-steel">{t.lab.testOpened(opened.length ? opened.join(", ") : t.lab.never)}</p>
    </>
  );
}

function E7({ b }: { b: EBlock }) {
  const t = useT();
  const values = [String(b.trials), String(b.train_trials), num(b.best_sharpe as number | null),
    num(b.median_sharpe as number | null), num(b.expected_best_noise_sharpe as number | null)];
  return (
    <dl className="num grid grid-cols-2 gap-3 text-sm">
      {t.lab.e7.map((k, i) => (
        <div key={k}><dt className="text-xs text-steel">{k}</dt><dd className="m-0 text-[20px] font-medium text-ink">{values[i]}</dd></div>))}
    </dl>
  );
}

export default function RuleLab() {
  const { meta } = useChoices();
  const t = useT();
  const q = useAsync(api.rulelab, []);
  const tr = useAsync(api.trials, []);
  const [win, setWin] = useState("train");
  const [cost, setCost] = useState("0.005");
  const d = q.data;
  const ready = d?.status === "ok";
  const windows = (d?.evidence.E6?.windows ?? {}) as Record<string, [string | null, string | null]>;

  return (
    <>
      <PageHeader eyebrow={t.lab.eyebrow} title={t.lab.title} lead={t.lab.lead}
        right={d && <Badge tone={ready ? "good" : "warn"}>{ready ? t.lab.ok : t.lab.notDefined}</Badge>} />

      <Card className="border-l-4 border-l-seafoam">
        <h2 className="text-[18px] font-medium">{t.lab.introTitle}</h2>
        <p className="mt-1 text-[15px] leading-relaxed text-ink-2">{t.lab.intro}</p>
      </Card>

      {q.error ? <ErrorBox error={q.error} /> : !d ? <Loading /> : (
        <>
          <Card className="flex flex-wrap items-end justify-between gap-5">
            <div className="flex flex-wrap items-end gap-5">
              <Segmented label={t.lab.window} value={win} onChange={setWin}
                options={["train", "validation", "test"].map((v) => ({
                  value: v, label: v === "test" && d.test_locked ? `${t.lab.samples.test} 🔒` : t.lab.samples[v],
                  disabled: v === "test" ? d.test_locked : !windows[v]?.[0],
                  title: v === "test" && d.test_locked ? t.lab.testLocked : !windows[v]?.[0] ? t.lab.setDates : undefined }))} />
              <Segmented label={t.lab.cost} value={cost} onChange={setCost} disabled={!ready}
                options={d.cost_levels.map((c) => ({ value: String(c), label: pct(c, 2), title: ready ? undefined : t.lab.costOff }))} />
            </div>
            <div className="flex items-center gap-3 rounded-ui border border-line px-4 py-2">
              <span className="num text-[28px] leading-none font-medium text-seafoam">{meta.trials}</span>
              <span className="text-xs leading-tight text-steel">{t.lab.confA}<br />{t.lab.confB}</span>
            </div>
          </Card>

          <AccentCard label={t.lab.verdictLabel}>
            {d.result_card.written ? d.result_card.lines.map((l, i) => <p key={i} className="mb-1 last:mb-0">{l}</p>)
              : t.lab.verdictEmpty(meta.trials, d.test_locked ? 0 : (d.evidence.E6.test_opened as string[]).length)}
          </AccentCard>

          <Card>
            <div className="text-xs font-medium uppercase tracking-wider text-steel">{t.lab.today(month(meta.as_of))}</div>
            {ready ? <p className="mt-2 text-sm text-ink-2">{t.lab.todaySee}</p> : (
              <p className="mt-2 text-[16px] text-ink-2">{t.lab.todayEmpty(month(meta.as_of))}</p>
            )}
          </Card>

          <Details summary={t.lab.cardDetails}><RuleCard card={d.rule_card} /></Details>

          <section aria-label={t.lab.evAria} className="flex flex-col gap-4">
            <div className="flex flex-wrap items-end justify-between gap-2">
              <h2 className="text-[28px] leading-tight font-medium">{t.lab.evTitle}</h2>
              <span className="text-xs text-steel">{t.lab.evSrc}</span>
            </div>
            {!ready && <p className="-mt-2 text-sm text-steel">{t.lab.awaitingText}</p>}
            <div className="grid gap-4 md:grid-cols-2">
              {Object.entries(d.evidence).map(([k, b]) => <EvidenceBlock key={k} id={k} b={b} />)}
            </div>
          </section>

          <Details summary={t.lab.ledgerDetails(meta.trials)}>
            {tr.error ? <ErrorBox error={tr.error} /> : !tr.data ? <Loading rows={1} /> : tr.data.rows.length === 0 ? (
              <Placeholder title={t.lab.ledgerEmptyT}>{t.lab.ledgerEmpty}</Placeholder>
            ) : (
              <Table head={tr.data.columns} rows={tr.data.rows.map((r) => tr.data!.columns.map((c) => String(r[c] ?? "")))} />
            )}
          </Details>
        </>
      )}
    </>
  );
}
