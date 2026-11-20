import { createContext, useCallback, useContext, useState, type MouseEvent, type ReactNode } from "react";
import { flushSync } from "react-dom";

export type Theme = "light" | "dark";

// Chart colours per theme (SVG strokes need concrete values). Column palette, DESIGN.md.
export const PALETTE = {
  light: { manager: "#111a4a", benchmark: "#7c7f88", rule: "#167e6c", other: "#cbcccf", grid: "#e3e4e8",
           text: "#6f727b", bad: "#b3261e", fan: "#111a4a", fanBench: "#7c7f88",
           classes: ["#111a4a", "#1e4199", "#0c6997", "#44b48b", "#88deeb", "#a9acb6", "#cbcccf"] },
  dark:  { manager: "#c9d3ff", benchmark: "#97a0b0", rule: "#44b48b", other: "#33485a", grid: "#1f3343",
           text: "#97a0b0", bad: "#ff8a80", fan: "#c9d3ff", fanBench: "#97a0b0",
           classes: ["#c9d3ff", "#6f8fe0", "#2f97c8", "#44b48b", "#88deeb", "#5b6878", "#3b4b5b"] },
};

type Ctx = { theme: Theme; toggle: (e: MouseEvent<HTMLButtonElement>) => void; colors: typeof PALETTE.light };
const ThemeContext = createContext<Ctx | null>(null);

function initial(): Theme {
  return document.documentElement.dataset.theme === "dark" ? "dark" : "light";
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setTheme] = useState<Theme>(initial);

  const apply = useCallback((t: Theme) => {
    document.documentElement.dataset.theme = t;
    try { localStorage.setItem("pfe-theme", t); } catch { /* private mode: theme just isn't remembered */ }
    setTheme(t);
  }, []);

  // The new theme is revealed as a circle that grows from the button until it covers the screen.
  const toggle = useCallback((e: MouseEvent<HTMLButtonElement>) => {
    const next: Theme = theme === "dark" ? "light" : "dark";
    const rect = e.currentTarget.getBoundingClientRect();
    const x = rect.left + rect.width / 2, y = rect.top + rect.height / 2;
    const radius = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
    const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const doc = document as Document & { startViewTransition?: (cb: () => void) => { ready: Promise<void> } };
    if (!doc.startViewTransition || reduce) { apply(next); return; }
    const t = doc.startViewTransition(() => { flushSync(() => apply(next)); });
    t.ready.then(() => {
      document.documentElement.animate(
        { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${radius}px at ${x}px ${y}px)`] },
        { duration: 650, easing: "cubic-bezier(.4,0,.2,1)", pseudoElement: "::view-transition-new(root)" },
      );
    });
  }, [theme, apply]);

  return <ThemeContext.Provider value={{ theme, toggle, colors: PALETTE[theme] }}>{children}</ThemeContext.Provider>;
}

export function useTheme() {
  const c = useContext(ThemeContext);
  if (!c) throw new Error("useTheme outside ThemeProvider");
  return c;
}
