import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import type { Meta } from "./api";

// Choices shared by all screens: the user picks a manager, savings and window once.
export type Choices = { manager: string; amount: number; window: string };
type Ctx = { meta: Meta; choices: Choices; set: (c: Partial<Choices>) => void };
const ChoicesContext = createContext<Ctx | null>(null);

export function ChoicesProvider({ meta, children }: { meta: Meta; children: ReactNode }) {
  const [choices, setChoices] = useState<Choices>({
    manager: meta.managers[0].key, amount: 3_000_000, window: meta.default_window,
  });
  return (
    <ChoicesContext.Provider value={{ meta, choices, set: (c) => setChoices((p) => ({ ...p, ...c })) }}>
      {children}
    </ChoicesContext.Provider>
  );
}

export function useChoices() {
  const c = useContext(ChoicesContext);
  if (!c) throw new Error("useChoices outside ChoicesProvider");
  return c;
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
