import { useEffect, useState } from "react";
import { api } from "./api";
import { ErrorBox, Loading } from "./components/ui";
import { month } from "./format";
import Composition from "./pages/Composition";
import DataPage from "./pages/DataPage";
import Forecast from "./pages/Forecast";
import Mix from "./pages/Mix";
import Overview from "./pages/Overview";
import Risk from "./pages/Risk";
import RuleLab from "./pages/RuleLab";
import { LANGS, useLang, useT } from "./i18n";
import { softly } from "./motion";
import { ClosedBanner, EligibilityProvider } from "./entities";
import { ChoicesProvider, useAsync, useChoices } from "./state";
import { useTheme } from "./theme";

const ROUTES = [
  { id: "overview", el: <Overview /> },
  { id: "mix", el: <Mix /> },
  { id: "risk", el: <Risk /> },
  { id: "composition", el: <Composition /> },
  { id: "forecast", el: <Forecast /> },
  { id: "rulelab", el: <RuleLab /> },
  { id: "data", el: <DataPage /> },
] as const;

function useRoute() {
  const read = () => (location.hash.replace(/^#\/?/, "") || "overview");
  const [route, setRoute] = useState(read);
  useEffect(() => {
    const onHash = () => setRoute(read());                       // back / forward buttons
    // In-app links (#/…) switch pages with a soft cross-fade and start at the top
    const onClick = (e: MouseEvent) => {
      const a = (e.target as Element | null)?.closest?.("a[href^='#/']") as HTMLAnchorElement | null;
      if (!a || e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;
      e.preventDefault();
      const next = a.getAttribute("href")!.slice(2);
      if (next === read()) return;
      softly(() => { history.pushState(null, "", `#/${next}`); setRoute(next); window.scrollTo({ top: 0 }); });
    };
    addEventListener("hashchange", onHash);
    addEventListener("popstate", onHash);
    document.addEventListener("click", onClick);
    return () => { removeEventListener("hashchange", onHash); removeEventListener("popstate", onHash); document.removeEventListener("click", onClick); };
  }, []);
  return route;
}

function ThemeButton() {
  const { theme, toggle } = useTheme();
  const t = useT();
  const dark = theme === "dark";
  return (
    <button type="button" onClick={toggle} aria-label={dark ? t.shell.toLight : t.shell.toDark}
      title={dark ? t.shell.light : t.shell.dark}
      className="grid h-10 w-10 place-items-center rounded-ui border border-line bg-card text-ink hover:bg-subtle">
      {dark ? (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
          <circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" strokeLinecap="round" />
        </svg>
      ) : (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
          <path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5Z" strokeLinejoin="round" />
        </svg>
      )}
    </button>
  );
}

function LangSwitch() {
  const { lang, setLang } = useLang();
  const t = useT();
  return (
    <div role="group" aria-label={t.shell.langAria}
      className="inline-flex h-10 overflow-hidden rounded-ui border border-line bg-card">
      {LANGS.map((l) => {
        const on = l === lang;
        const d = { en: { code: "EN", name: "English" }, ru: { code: "RU", name: "Русский" }, kk: { code: "KZ", name: "Қазақша" } }[l];
        return (
          <button key={l} type="button" lang={l} aria-pressed={on} title={d.name} aria-label={d.name}
            onClick={() => setLang(l)}
            className={`num min-w-10 border-r border-line px-2.5 text-xs font-semibold tracking-wide last:border-r-0 transition-colors
              ${on ? "bg-navy text-navy-fg" : "text-ink-2 hover:bg-subtle"}`}>
            {d.code}
          </button>);
      })}
    </div>
  );
}

function HonestyCapsule() {
  const { meta, choices } = useChoices();
  const t = useT();
  const w = meta.window_dates[choices.window];
  return (
    <div className="num flex items-center gap-2 rounded-full border border-line bg-card px-3 py-1 text-[11px] font-medium tracking-wide whitespace-nowrap text-steel"
      title={t.shell.capsuleTitle(meta.pull_dates.join(", "), month(meta.as_of))}>
      <span className="h-1.5 w-1.5 rounded-full bg-seafoam-600" aria-hidden="true" />
      {t.shell.capsule(w.start, w.end, meta.trials)}
    </div>
  );
}

/**
 * Phone screens: the header slides away while scrolling down (more room to read) and comes back
 * as soon as the user scrolls up, or near the top of the page. Wider screens keep it fixed.
 */
function useHideOnScroll() {
  const [hidden, setHidden] = useState(false);
  useEffect(() => {
    let last = scrollY, ticking = false;
    const onScroll = () => {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(() => {
        const y = scrollY, dy = y - last;
        if (y < 80) setHidden(false);
        else if (dy > 6) setHidden(true);
        else if (dy < -6) setHidden(false);
        if (Math.abs(dy) > 6 || y < 80) last = y;
        ticking = false;
      });
    };
    addEventListener("scroll", onScroll, { passive: true });
    return () => removeEventListener("scroll", onScroll);
  }, []);
  return [hidden, setHidden] as const;
}

function Shell() {
  const route = useRoute();
  const t = useT();
  const [hidden, setHidden] = useHideOnScroll();
  const current = ROUTES.find((r) => r.id === route) ?? ROUTES[0];
  return (
    <div className="min-h-screen">
      <header className={`sticky top-0 z-30 border-b border-line bg-canvas/95 backdrop-blur md:bg-canvas/85 transition-transform duration-300 ease-out
        ${hidden ? "max-md:-translate-y-full max-md:shadow-none" : "translate-y-0"}`}
        onFocusCapture={() => setHidden(false)}>
        <div className="mx-auto flex min-h-[62px] max-w-[1200px] flex-wrap items-center gap-x-6 gap-y-2 px-4 py-2 sm:px-6">
          <a href="#/overview" className="flex items-center gap-2 font-semibold tracking-[-0.01em] text-ink no-underline">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <rect x="2" y="2" width="20" height="20" rx="5" fill="currentColor" />
              <path d="M6 16l4-5 3 3 5-7" stroke="var(--c-card)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            Pension Fund Evaluator
          </a>
          <nav aria-label={t.shell.navAria} className="order-3 -mx-1 flex w-full gap-1 overflow-x-auto md:order-none md:w-auto md:flex-1">
            {ROUTES.map((r) => (
              <a key={r.id} href={`#/${r.id}`} aria-current={r.id === current.id ? "page" : undefined}
                className={`rounded-ui px-3 py-1.5 text-sm whitespace-nowrap no-underline transition-colors
                  ${r.id === current.id ? "bg-navy font-medium text-navy-fg" : "text-ink-2 hover:bg-subtle"}`}>
                {t.shell.nav[r.id]}
              </a>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-2 sm:gap-3"><LangSwitch /><ThemeButton /></div>
        </div>
        <div className="mx-auto hidden max-w-[1200px] px-4 pb-2 sm:flex sm:px-6"><HonestyCapsule /></div>
      </header>
      <main key={current.id} className="page mx-auto flex max-w-[1200px] flex-col gap-8 px-4 py-8 sm:px-6 sm:py-10"><ClosedBanner />{current.el}</main>
      <footer className="mx-auto max-w-[1200px] px-4 pb-10 text-xs text-steel sm:px-6">{t.shell.footer}</footer>
    </div>
  );
}

export default function App() {
  const meta = useAsync(api.meta, []);
  if (meta.loading) return <Loading />;
  if (meta.error || !meta.data) return <div className="p-6"><ErrorBox error={meta.error} /></div>;
  return <ChoicesProvider meta={meta.data}><EligibilityProvider><Shell /></EligibilityProvider></ChoicesProvider>;
}
