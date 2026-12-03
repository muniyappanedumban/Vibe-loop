/** An open app also re-reads the admin's settings every few minutes (limits.configRefreshMin; 0 = only at start, on coming back and at sign-in).
 *  Each wait is 80–120 % of that, so phones don't all ask at once. Pure (test/configRefresh.test.ts). */
export const REFRESH_MIN = 10;
export const waitMs = (minutes: number, random: number) => Math.round((minutes > 0 ? minutes : REFRESH_MIN) * 60_000 * (0.8 + 0.4 * random));
/** ageMs: since the settings were last read. Read less than half a wait ago (the app just came back): not again. */
export const due = (minutes: number, open: boolean, ageMs: number) => minutes > 0 && open && ageMs >= minutes * 30_000;
type Deps = { minutes: () => number; open: () => boolean; ageMs: () => number; load: () => unknown };
export function startConfigRefresh(d: Deps): () => void {
  let timer: ReturnType<typeof setTimeout>;
  const next = () => { timer = setTimeout(() => { if (due(d.minutes(), d.open(), d.ageMs())) d.load(); next(); }, waitMs(d.minutes(), Math.random())); };
  next(); return () => clearTimeout(timer);
}
