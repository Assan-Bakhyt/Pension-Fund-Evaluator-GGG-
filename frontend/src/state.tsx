import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import type { Meta, PersonalIn } from "./api";

export type Sex = "male" | "female" | "unspecified";

// Choices shared by all screens (product v3): who the saver is (age, sex — session only, never stored),
// which companies are ticked, the headline manager, savings and window.
export type Choices = {
  manager: string; amount: number; window: string;
  age: number | null; sex: Sex; selected: string[];
  mix: Record<string, number>;          // pension mix: private manager -> % typed by the saver (ENPF/NBK gets the rest)
  salary: number; retireAge: number | null;   // "at retirement" step and the Forecast page (null = default for the age)
  // client profile shared by the Strategy and Personalized Strategy tabs (session only, never stored)
  opv: number;                          // monthly compulsory pension contribution, ₸
  incomeMode: "opv" | "salary";         // Personalized Strategy: OPV typed, or salary (OPV = 10% computed by the core)
  employed: boolean;                    // still employed: future contributions; no -> C = 0
  // Personalized Strategy answers (session only), shared so "Choose yourself" shows the same recommendation
  rtAnswers: (number | null)[];         // three risk questions, 0 / 0.5 / 1
  lossLimit: number | null;             // L in % (null = "don't know", no limit)
  nbrkMode: "auto" | "manual"; nbrkShare: number;
  useCurrent: boolean; currentWeights: Record<string, number>;
  autoPicked: boolean;                  // available companies were ticked once, after the age was first entered
};
type Ctx = { meta: Meta; choices: Choices; set: (c: Partial<Choices>) => void; toggle: (key: string) => void };
const ChoicesContext = createContext<Ctx | null>(null);

/** Keep the register order whatever order the boxes were ticked in. */
function ordered(meta: Meta, keys: Iterable<string>) {
  const s = new Set(keys);
  return meta.entities.map((e) => e.data_key).filter((k) => s.has(k));
}

export function ChoicesProvider({ meta, children }: { meta: Meta; children: ReactNode }) {
  const [choices, setChoices] = useState<Choices>(() => ({
    manager: meta.managers[0].key, amount: 3_000_000, window: meta.default_window,
    age: null, sex: "unspecified",
    selected: meta.entities.filter((e) => e.default_selected).map((e) => e.data_key),
    mix: {}, salary: 400_000, retireAge: null, autoPicked: false,
    opv: 60_000, incomeMode: "opv", employed: true,
    rtAnswers: [null, null, null], lossLimit: null, nbrkMode: "auto", nbrkShare: 25,
    useCurrent: false, currentWeights: { NBRK: 100 },
  }));
  const ipm = new Set(meta.managers.map((m) => m.key));

  const set = (c: Partial<Choices>) => setChoices((p) => {
    const next = { ...p, ...c };
    if (c.selected) next.selected = ordered(meta, c.selected);
    // The headline manager is always ticked: picking it ticks it; unticking it moves the headline on.
    if (c.manager && !next.selected.includes(c.manager)) next.selected = ordered(meta, [...next.selected, c.manager]);
    if (!next.selected.includes(next.manager)) next.manager = next.selected.find((k) => ipm.has(k)) ?? next.manager;
    return next;
  });
  const toggle = (key: string) => set({
    selected: choices.selected.includes(key) ? choices.selected.filter((k) => k !== key) : [...choices.selected, key],
  });
  return <ChoicesContext.Provider value={{ meta, choices, set, toggle }}>{children}</ChoicesContext.Provider>;
}

export function useChoices() {
  const c = useContext(ChoicesContext);
  if (!c) throw new Error("useChoices outside ChoicesProvider");
  return c;
}

/** The ticked private managers, and the headline one (null if none is ticked). */
export function useSelection() {
  const { meta, choices } = useChoices();
  const ipm = choices.selected.filter((k) => k !== meta.benchmark.key);
  const focus = ipm.includes(choices.manager) ? choices.manager : (ipm[0] ?? null);
  return { keys: choices.selected, ipm, focus };
}

/** The mix as sent to the core: only ticked managers that may receive savings, with a share typed in. */
export function useMixRequest(allocatable: (k: string) => boolean) {
  const { choices } = useChoices();
  const { keys, ipm } = useSelection();
  const weights_pct = Object.fromEntries(ipm.filter((k) => allocatable(k) && (choices.mix[k] ?? 0) > 0)
    .map((k) => [k, choices.mix[k]]));
  return { weights_pct, keys, window: choices.window, amount: choices.amount, age: choices.age, sex: choices.sex,
           rebalance: "none" as const, active: Object.keys(weights_pct).length > 0 };
}

/** Retirement age shown in the inputs: the saver's choice, else 63 (the Forecast default) or the next year of age. */
export function retireAgeFor(age: number, chosen: number | null, max: number) {
  return Math.min(max, chosen ?? Math.max(63, age + 1));
}

/** The value, but only after it stopped changing for `ms` (typing a number does not fire a request per key). */
export function useDebounced<T>(value: T, ms = 250) {
  const [v, setV] = useState(value);
  useEffect(() => { const id = setTimeout(() => setV(value), ms); return () => clearTimeout(id); }, [value, ms]);
  return v;
}

/** Load async data; re-runs when `deps` change. Errors are shown, never hidden. */
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[]) {
  const [state, setState] = useState<{ data?: T; error?: unknown; loading: boolean }>({ loading: true });
  useEffect(() => {
    let live = true;
    setState((s) => ({ ...s, loading: true, error: undefined }));
    fn().then((data) => live && setState({ data, loading: false }))
        .catch((error) => live && setState({ error, loading: false }));
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return state;
}

/** The Personalized Strategy request built from the shared profile and answers (null while the profile is not
 * usable). `withAnswers` false: profile numbers only (years, HCR), as on the home page's quick estimate. */
export function usePersonalRequest(withAnswers = true): PersonalIn | null {
  const { choices: c } = useChoices();
  const typed = c.incomeMode === "salary" ? c.salary : c.opv;
  const ready = c.age != null && c.age >= 18 && c.age <= 100 && c.amount >= 0 && (!c.employed || typed > 0);
  if (!ready) return null;
  const answered = c.rtAnswers.every((a) => a != null);
  return {
    objective: "personal", age: c.age!, sex: c.sex, amount: c.amount, income_mode: c.incomeMode,
    contribution: c.opv, salary: c.salary, still_employed: c.employed,
    rt_answers: withAnswers && answered ? (c.rtAnswers as number[]) : null,
    limit: c.lossLimit, nbrk_mode: c.nbrkMode, nbrk: c.nbrkShare,
    current_weights: c.useCurrent ? c.currentWeights : null,
  };
}

