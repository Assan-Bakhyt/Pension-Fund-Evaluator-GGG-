import { flushSync } from "react-dom";

type VT = { ready: Promise<void> };
type Doc = Document & { startViewTransition?: (cb: () => void) => VT };

/**
 * Apply a UI change with a soft cross-fade (page switch, language switch).
 * Uses the View Transitions API where the browser has it; otherwise the change is instant.
 * Respects "reduce motion".
 */
export function softly(update: () => void, ms = 320) {
  const doc = document as Doc;
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!doc.startViewTransition || reduce) { update(); return; }
  const tr = doc.startViewTransition(() => { flushSync(update); });
  tr.ready.then(() => {
    const o = { duration: ms, easing: "cubic-bezier(.4,0,.2,1)" };
    document.documentElement.animate({ opacity: [0, 1] }, { ...o, pseudoElement: "::view-transition-new(root)" });
    document.documentElement.animate({ opacity: [1, 0] }, { ...o, pseudoElement: "::view-transition-old(root)" });
  }).catch(() => { /* transition skipped: the change is already applied */ });
}
