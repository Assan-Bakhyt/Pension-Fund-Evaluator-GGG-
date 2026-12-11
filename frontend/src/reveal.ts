// Scroll reveal (DECISIONS #66): blocks of the page rise in softly when they scroll into view; blocks that are
// already on screen rise in one after another. Decoration only — it adds and removes CSS classes, nothing else.
// One mechanism for every page: an IntersectionObserver for the blocks and a MutationObserver for blocks that
// React adds later (data loaded, a quiz step, an opened fold). Off with "reduce motion"; never hides print.
import { useEffect } from "react";

// Blocks that reveal: the page's top-level blocks, the next level, and the card-like boxes inside them
const SELECTOR = [
  ":scope > *", ":scope > * > *", "figure", "details",
  '[class*="rounded-[var(--radius-card)]"]', '[class*="rounded-[28px]"]', '[class*="rounded-[24px]"]',
  '[class*="rounded-[22px]"]', '[class*="rounded-[20px]"]', '[class*="rounded-[18px]"]',
].join(", ");
// Elements with their own entrance animation, tooltips, and anything inside them, are left alone
const SKIP = ".float-in, .q-next, .q-back, .grow-x, .pop, .travel, .tip-in, [role=tooltip], .no-reveal, summary";

export function useScrollReveal(key: unknown) {
  useEffect(() => {
    const main = document.querySelector("main");
    if (!main || matchMedia("(prefers-reduced-motion: reduce)").matches || !("IntersectionObserver" in window)) return;

    const done = (el: HTMLElement) => {
      el.classList.remove("reveal", "in");
      el.style.animationDelay = "";
    };
    const io = new IntersectionObserver((entries) => {
      let i = 0;
      for (const e of entries) {
        if (!e.isIntersecting) continue;
        const el = e.target as HTMLElement;
        io.unobserve(el);
        el.style.animationDelay = `${Math.min(i++ * 80, 400)}ms`;   // neighbours appear one after another
        el.classList.add("in");
        el.addEventListener("animationend", () => done(el), { once: true });
        setTimeout(() => done(el), 1400);                            // safety: never stay half-faded
      }
    }, { rootMargin: "0px 0px -6% 0px", threshold: 0.05 });

    const scan = () => {
      main.querySelectorAll<HTMLElement>(SELECTOR).forEach((el) => {
        if (el.dataset.rv) return;
        el.dataset.rv = "1";
        if (el.matches(SKIP) || el.parentElement?.closest(SKIP) || el.offsetHeight < 24) return;
        el.classList.add("reveal");
        io.observe(el);
      });
    };
    scan();
    let frame = 0;
    const mo = new MutationObserver(() => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(scan);
    });
    mo.observe(main, { childList: true, subtree: true });
    // Safety net: anything still hidden above the bottom of the screen after a moment is shown
    const net = setInterval(() => {
      main.querySelectorAll<HTMLElement>(".reveal:not(.in)").forEach((el) => {
        if (el.getBoundingClientRect().top < innerHeight) { io.unobserve(el); done(el); }
      });
    }, 2000);
    return () => { io.disconnect(); mo.disconnect(); clearInterval(net); cancelAnimationFrame(frame); };
  }, [key]);
}
