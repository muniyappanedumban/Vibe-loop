// The safe word's alarm on this phone: when it waits, when it is tried again, when it is over. Pure (test/safeAlarm.test.ts); lib/safeWord.ts does the work.
export type Alarm = { at: number; tries: number; state: 'wait' | 'sent' | 'nobody' | 'late' };
export const LIVE_MS = 86_400_000, AGAIN_MS = 600_000;
/** The word was written. One that still waits keeps the time it was first written; one that just went out isn't doubled by the same tap (the server's own rule covers the rest). */
export const written = (a: Alarm | null, now: number): Alarm => (a && (a.state === 'wait' || a.state === 'sent') && now - a.at < (a.state === 'wait' ? LIVE_MS : 5_000) ? a : { at: now, tries: 0, state: 'wait' });
/** After a try. 0: no answer at all. 409: nobody is chosen. 404: the part is switched off, nothing is kept. Anything else is tried again for a day: an alarm isn't dropped for an answer nobody expected. */
export const tried = (a: Alarm, status: number, now: number): Alarm | null => status === 404 ? null
  : status >= 200 && status < 300 ? { ...a, state: 'sent' } : status === 409 ? { ...a, state: 'nobody' } : now - a.at >= LIVE_MS ? { ...a, state: 'late' } : { ...a, tries: a.tries + 1 };
/** Milliseconds to the next try; null: nothing waits. */
export const nextTry = (a: Alarm | null): number | null => (a?.state === 'wait' ? Math.min(300_000, 5_000 * 2 ** Math.min(a.tries, 6)) : null);
/** What the page of the safe word still says about it: for a day, then it is forgotten. */
export const shown = (a: Alarm | null, now: number): Alarm | null => (a && now - a.at < LIVE_MS + AGAIN_MS ? a : null);
/** Whole minutes the alarm waited. */
export const lateBy = (a: Alarm, now: number): number => Math.min(1500, Math.max(0, Math.floor((now - a.at) / 60_000)));
