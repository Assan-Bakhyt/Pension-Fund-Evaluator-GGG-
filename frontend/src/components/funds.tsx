// The final split as one bar and a list of funds with their share and amount — only funds with a share above 0
// (DESIGN_SPEC §2, DECISIONS #65). Weights and amounts come from the API; nothing is computed, only filtered.
import { Logo, useEntities } from "../entities";
import { kzt, pct, wpct } from "../format";
import { useNames, useT } from "../i18n";
import { HelpTip } from "./ui";

/** Fund shares as one bar and a list, only funds with a share above 0 (DESIGN_SPEC §2). */
export function FundList({ funds, weights, amounts }: { funds: string[]; weights: number[]; amounts: number[] }) {
  const d = useT().ds;
  const names = useNames();
  const { byKey, colour } = useEntities();
  const held = funds.map((k, i) => ({ k, w: weights[i], a: amounts[i] })).filter((x) => x.w > 0);
  return (
    <div className="flex flex-col gap-4">
      <div className="grow-x flex h-11 w-full overflow-hidden rounded-[12px] bg-subtle" role="img"
        aria-label={held.map((x) => `${names[x.k]} ${pct(x.w, 0)}`).join(", ")}>
        {held.map((x) => (
          <span key={x.k} className="num flex min-w-0 items-center justify-center border-r-2 border-card text-[13px] font-bold text-white last:border-r-0"
            style={{ width: `${x.w * 100}%`, background: colour(x.k) }}>{x.w >= 0.07 ? wpct(x.w) : ""}</span>))}
      </div>
      <ul className="flex flex-col divide-y divide-line">
        {held.map((x) => (
          <li key={x.k} className="-mx-2 grid grid-cols-[minmax(0,1fr)_auto_auto] items-center gap-x-3 rounded-[10px] px-2 py-3 transition-colors hover:bg-subtle sm:gap-x-5">
            <span className="flex min-w-0 items-center gap-2 text-[15px] font-semibold text-ink sm:gap-2.5 sm:text-[16px]">
              {byKey[x.k] ? <Logo e={byKey[x.k]} size={26} /> : <span className="h-3 w-3 rounded-full" style={{ background: colour(x.k) }} />}
              <span className="min-w-0 break-words">{names[x.k]}</span>
              <HelpTip>{x.k === "NBRK" ? d.nbkTip : d.managerTip}</HelpTip>
            </span>
            <b className="num text-[16px] text-ink">{wpct(x.w)}</b>
            <span className="num text-right text-[15px] text-ink-2">{kzt(x.a)}</span>
          </li>))}
      </ul>
    </div>);
}

