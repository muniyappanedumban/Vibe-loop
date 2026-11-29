// Pull to refresh, shared: each screen's data hooks register how to re-read their data, and Screen / CScreen runs them all
// on a pull. Loaders must REJECT on failure (so the screen can say so) and only replace server data, never typed text.
import React, { createContext, useContext, useEffect, useMemo, useRef, useState } from 'react';

type Loader = () => Promise<unknown>;
type Scope = { add: (r: { current: Loader | null }) => () => void; run: () => Promise<void>; count: number };
const Ctx = createContext<Scope | null>(null);

/** One per route (Gate.tsx), above the screen component whose hooks register. */
export function RefreshScope({ children }: { children: React.ReactNode }) {
  const set = useRef(new Set<{ current: Loader | null }>()).current; const [count, setCount] = useState(0);
  const value = useMemo<Scope>(() => ({
    count,
    add: r => { set.add(r); setCount(set.size); return () => { set.delete(r); setCount(set.size); }; },
    run: async () => { const rs = await Promise.allSettled([...set].map(async r => r.current?.())); const bad = rs.find(x => x.status === 'rejected'); if (bad) throw (bad as PromiseRejectedResult).reason; },
  }), [count, set]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
/** Register a loader while mounted; null = nothing to load right now. `loaded` = this data has been shown: then any failure
 *  counts. A card that never loaded because it is switched off (403/404) must not make every pull on its screen fail. */
export function useRefreshable(load: Loader | null, loaded = true) {
  const scope = useContext(Ctx); const ref = useRef<Loader | null>(null); const add = useRef(scope?.add); add.current = scope?.add; const has = !!load;
  ref.current = load && (() => load().catch((e: any) => { if (!loaded && (e?.status === 403 || e?.status === 404)) return; throw e; }));
  useEffect(() => (has ? add.current?.(ref) : undefined), [has]);
}
export function useScopeRefresh(): (() => Promise<void>) | undefined { const s = useContext(Ctx); return s && s.count > 0 ? s.run : undefined; }
