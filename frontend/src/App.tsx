import { useEffect, useState } from "react";
import { api } from "./api";
import { ErrorBox, Loading } from "./components/ui";
import Composition from "./pages/Composition";
import Home from "./pages/Home";
import DataPage from "./pages/DataPage";
import Forecast from "./pages/Forecast";
import Mix from "./pages/Mix";
import Overview from "./pages/Overview";
import Risk from "./pages/Risk";
import Strategy from "./pages/Strategy";
import RuleLab from "./pages/RuleLab";
import { LANGS, useLang, useT } from "./i18n";
import { softly } from "./motion";
import { useScrollReveal } from "./reveal";
import { ClosedBanner, EligibilityProvider } from "./entities";
import { ChoicesProvider, useAsync } from "./state";
import { useTheme } from "./theme";

// A route may have a sub-section after a slash (#/strategy/compare): `sub` is that part.
const ROUTES: { id: string; el: (sub: string) => JSX.Element }[] = [
  { id: "home", el: () => <Home /> },
  { id: "strategy", el: (sub) => <Strategy sub={sub} /> },
  { id: "overview", el: () => <Overview /> },
  { id: "mix", el: () => <Mix /> },
  { id: "risk", el: () => <Risk /> },
  { id: "composition", el: () => <Composition /> },
  { id: "forecast", el: () => <Forecast /> },
  { id: "rulelab", el: () => <RuleLab /> },
  { id: "data", el: () => <DataPage /> },
];
// Old links keep working: the Personalized Strategy is now the Strategy page's first sub-section (DECISIONS #60)
const ALIASES: Record<string, string> = { personal: "strategy" };

// Menu of the redesign (DESIGN_SPEC §1, DECISIONS #65): My strategy · Choose yourself · Compare · Risk · Funds.
// Reachable by URL and from the footer, not in the menu: About data, Rule B1, the Rule Lab (course evidence);
// the Pension mix (DESIGN_SPEC) and the Forecast (DECISIONS #42) by URL only.
const MENU = [
  { href: "strategy", label: "strategy", on: (r: string) => r === "strategy" },
  { href: "strategy/compare", label: "compare", on: (r: string) => r === "strategy/compare" },
  { href: "overview", label: "overview", on: (r: string) => r === "overview" },
  { href: "risk", label: "risk", on: (r: string) => r === "risk" },
  { href: "composition", label: "composition", on: (r: string) => r === "composition" },
];

function useRoute() {
  const read = () => {
    const h = location.hash.replace(/^#\/?/, "") || "home";
    if (ALIASES[h]) history.replaceState(null, "", `#/${ALIASES[h]}`);   // show the current address
    return ALIASES[h] ?? h;
  };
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
      className="grid h-9 w-9 place-items-center rounded-[10px] border border-line bg-card text-ink hover:bg-subtle md:h-10 md:w-10">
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
      className="inline-flex h-9 gap-0.5 overflow-hidden rounded-[10px] border border-line bg-card p-[3px] md:h-10">
      {LANGS.map((l) => {
        const on = l === lang;
        const d = { en: { code: "EN", name: "English" }, ru: { code: "RU", name: "Русский" }, kk: { code: "KZ", name: "Қазақша" } }[l];
        return (
          <button key={l} type="button" lang={l} aria-pressed={on} title={d.name} aria-label={d.name}
            onClick={() => setLang(l)}
            className={`num min-w-8 rounded-[7px] px-2 text-xs font-semibold tracking-wide transition-colors md:min-w-9 md:px-2.5
              ${on ? "bg-navy text-navy-fg" : "text-ink-2 hover:bg-subtle hover:text-ink"}`}>
            {d.code}
          </button>);
      })}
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
  const d = t.ds;
  const [hidden, setHidden] = useHideOnScroll();
  const [base, ...rest] = route.split("/");
  const current = ROUTES.find((r) => r.id === base) ?? ROUTES[0];
  const home = current.id === "home";
  useScrollReveal(current.id);
  return (
    <div className="flex min-h-screen flex-col">
      <header className={`sticky top-0 z-30 border-b border-line bg-card/95 backdrop-blur dark:bg-canvas/90 transition-transform duration-300 ease-out
        ${hidden ? "max-md:-translate-y-full max-md:shadow-none" : "translate-y-0"}`}
        onFocusCapture={() => setHidden(false)}>
        <div className="mx-auto grid max-w-[1240px] grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-1 px-4 pt-2 sm:px-8 md:flex md:min-h-[68px] md:gap-x-7 md:py-2">
          <a href="#/home" className="group flex min-w-0 items-center gap-2.5 text-[15px] font-bold tracking-[-0.01em] whitespace-nowrap text-ink no-underline md:text-[18px]">
            <span className="grid h-8 w-8 shrink-0 place-items-center rounded-[9px] bg-navy transition-transform duration-300 group-hover:-rotate-6 group-hover:scale-110 dark:bg-hero" aria-hidden="true">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="var(--c-lime)" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round">
                <path d="M3 17l6-6 4 4 8-8" /></svg>
            </span>
            <span className="truncate">Pension Fund Evaluator</span>
          </a>
          <nav aria-label={t.shell.navAria} className="no-scrollbar nav-fade col-span-2 row-start-2 -mx-1 flex gap-1 overflow-x-auto md:mx-0 md:flex-1 md:gap-2 md:self-stretch">
            {MENU.map((m) => {
              const on = m.on(route);
              return (
                <a key={m.href} href={`#/${m.href}`} aria-current={on ? "page" : undefined}
                  className={`flex items-center px-2.5 py-2 text-[15px] whitespace-nowrap no-underline transition-[color,box-shadow] duration-200 hover:shadow-[inset_0_-2px_0_var(--c-line)]
                    ${on ? "font-bold text-ink shadow-[inset_0_-2px_0_var(--c-ink)]" : "font-medium text-ink-2 hover:text-ink"}`}>
                  {d.nav[m.label]}
                </a>);
            })}
          </nav>
          <div className="col-start-2 row-start-1 flex items-center gap-1.5 sm:gap-3 md:ml-auto"><LangSwitch /><ThemeButton /></div>
        </div>
      </header>
      {home ? <main key="home" className="page flex-1">{current.el("")}</main> : (
        <main key={current.id} className="page mx-auto flex w-full max-w-[1200px] flex-1 flex-col gap-8 px-4 py-8 sm:px-8 sm:py-10">
          <ClosedBanner />{current.el(rest.join("/"))}</main>)}
      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-[1240px] flex-col gap-3 px-4 py-8 text-[13px] text-steel sm:px-8">
          <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
            <span>{d.footerProject}</span>
            <nav aria-label={d.footerLinks.data} className="flex flex-wrap gap-x-5 gap-y-1">
              {(["data", "b1", "lab"] as const).map((k) => (
                <a key={k} href={k === "data" ? "#/data" : k === "b1" ? "#/strategy/b1" : "#/rulelab"}
                  className="text-steel underline-offset-2 hover:text-ink hover:underline">{d.footerLinks[k]}</a>))}
            </nav>
          </div>
          <span>{t.shell.footer}</span>
        </div>
      </footer>
    </div>
  );
}

export default function App() {
  const meta = useAsync(api.meta, []);
  if (meta.loading) return <Loading />;
  if (meta.error || !meta.data) return <div className="p-6"><ErrorBox error={meta.error} /></div>;
  return <ChoicesProvider meta={meta.data}><EligibilityProvider><Shell /></EligibilityProvider></ChoicesProvider>;
}
