// What the open page asked for and did not get, because of the connection or the server (26 Dec 2026). The frame shows one line for all of it with one "Try again"
// (LostLine in App.tsx), so no page stays silently empty. Pure; test/lostReads.test.ts.
const lost = new Set<string>(), seers = new Set<() => void>(); let count = 0;
const tell = () => { count = lost.size; seers.forEach(f => f()); };
export const lostCount = () => count;
export const onLost = (f: () => void) => { seers.add(f); return () => { seers.delete(f); }; };
export function forgetLost() { if (lost.size) { lost.clear(); tell(); } }
/** Only the connection (0) and a fault of the server count. "Not found", "no rights" and a 503 with its own words ("no key is set") are answers. */
export const isLoss = (status: number, detail?: unknown) => status === 0 || (status >= 500 && !detail);
/** asksAgain: useApi asks by itself on "Try again". A page that reads with api() cannot; those are marked "!". */
export function noteLost(path: string, gone: boolean, asksAgain = false) {
  const k = (asksAgain ? '' : '!') + path; if (gone === lost.has(k)) return;
  if (gone) lost.add(k); else lost.delete(k); tell();
}
/** One press for all of it. `openAgain` opens the page again for the reads that cannot ask by themselves; it answers false when something typed would be lost, and then their line stays. */
export function askLost(askAll: () => void, openAgain: () => boolean) {
  const rest = [...lost].filter(k => k[0] === '!'); lost.clear(); askAll();
  if (rest.length && !openAgain()) rest.forEach(k => lost.add(k));
  tell();
}
