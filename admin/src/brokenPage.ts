/** When a page can't be drawn (PageGuard.tsx). Pure; the same file in admin/src and web/src, admin/test/brokenPage.test.ts. */
const GONE = /dynamically imported module|Importing a module script failed|Unable to preload CSS|not a valid JavaScript MIME type/i;      // in the words of Chrome and Firefox, Safari, our builder, Safari again
/** The file of this page did not come: a new version was released while the page was open, or the connection broke. */
export const isGone = (e: unknown): boolean => GONE.test(e instanceof Error ? e.message : String(e));

type Browser = { answers: () => Promise<boolean>; keep: Pick<Storage, 'getItem' | 'setItem'>; now: () => number; load: () => void };
const KEY = 'vl.loadedAgain';
const here = (): Browser => ({ answers: () => fetch(location.pathname, { method: 'HEAD', cache: 'no-store' }).then(r => r.ok), keep: sessionStorage, now: Date.now, load: () => location.reload() });
/** Loads the new version by itself: only when the server answers, and once a minute at most, so a file that is really missing can't make it go round and round. */
export async function loadAgain(browser: () => Browser = here): Promise<boolean> {
  try { const b = browser(); if (Number(b.keep.getItem(KEY)) > b.now() - 60_000 || !await b.answers()) return false; b.keep.setItem(KEY, String(b.now())); b.load(); return true; }
  catch { return false; }      // no storage or no connection: the button is there
}
