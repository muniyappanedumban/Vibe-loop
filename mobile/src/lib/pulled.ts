// Pull to refresh asks a screen's own loaders again, not only the account's data (owner: refresh works everywhere). Screens name their loaders with usePulled.
type Load = { current: () => unknown };
const loaders = new Map<string, Set<Load>>();
let seen: Promise<unknown>[] | null = null;
/** lib/api.call hands every read here, so a pull knows what its loaders asked for, however they are written. */
export const reading = <T,>(p: Promise<T>): Promise<T> => { seen?.push(p); return p; };
export function addLoader(screen: string, l: Load) {
  const s = loaders.get(screen) ?? new Set<Load>(); loaders.set(screen, s); s.add(l);
  return () => { s.delete(l); if (!s.size && loaders.get(screen) === s) loaders.delete(screen); };
}
/** A refusal (4xx) is the screen's to explain; no connection or a server error means the pull failed. */
const broke = (e: any) => !(e?.status >= 400 && e?.status < 500);
/** Runs the screen's loaders and waits for what they ask. Rejects when one couldn't be read: a failed pull must not look like a good one. */
export async function pullScreen(screen?: string): Promise<void> {
  const asked: Promise<unknown>[] = []; seen = asked;
  try { for (const l of [...(loaders.get(screen ?? '') ?? [])]) asked.push(Promise.resolve(l.current())); } finally { seen = null; }
  const bad = (await Promise.allSettled(asked)).find(r => r.status === 'rejected' && broke(r.reason));
  if (bad) throw (bad as PromiseRejectedResult).reason;
}
