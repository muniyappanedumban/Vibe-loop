/** Signed viewer links (server: media_scope). A picture or video that isn't for everybody doesn't open by its plain /media/ address; answers carry `view: {plain: signed}`
 *  (and `<key>View` beside a `<key>`, such as photo/photoView). They are used to SHOW the file only: what is saved or sent stays the plain address.
 *  Kept per account: a link signed for one account is never shown to another. Imports nothing, so api.ts can use it. */
type Entry = { signed: string; account: string | null; exp: number };
const links = new Map<string, Entry>(); const MAX = 2000;
const plain = (u: unknown): u is string => typeof u === 'string' && u.startsWith('/media/');
/** When a link ends (its own `exp`, in seconds); one that doesn't say is taken for five minutes. */
const ends = (s: string, now: number): number => { const m = /[?&]exp=(\d{9,11})(?:&|$)/.exec(s); return m ? +m[1] * 1000 : now + 300_000; };
/** The link that is there stays while it is good: another address for the same picture would load it again before the person's eyes. */
const put = (p: unknown, s: unknown, account: string | null, now: number) => {
  if (!plain(p) || typeof s !== 'string' || !s.startsWith(p + '?')) return;   // only a link to the same file: what somebody wrote can't put another picture there
  const old = links.get(p);
  // a picture just published to some people gets another kind of link (vsig, for this viewer), and the private one it had before opens nothing from then on
  const kind = (x: string) => /[?&]vsig=/.test(x);
  if (old && old.account === account && old.exp > now + 60_000 && kind(old.signed) === kind(s)) return;
  links.delete(p); links.set(p, { signed: s, account, exp: ends(s, now) }); if (links.size > MAX) links.delete(links.keys().next().value as string);
};
/** Every `view` map and every `<key>View` beside a `<key>`, at any depth up to 8. */
export function noteViews(d: unknown, account: string | null, now = Date.now()): void {
  const go = (v: any, depth: number) => {
    if (depth > 8 || !v || typeof v !== 'object') return;
    if (Array.isArray(v)) { for (const x of v) go(x, depth + 1); return; }
    for (const k in v) { const x = v[k];
      if (typeof x === 'string') { if (k.length > 4 && k.endsWith('View')) put(v[k.slice(0, -4)], x, account, now); }
      else if (k === 'view' && x && typeof x === 'object' && !Array.isArray(x)) { for (const p in x) put(p, x[p], account, now); }
      else go(x, depth + 1); }
  };
  go(d, 0);
}
/** The address to show a picture at: the signed one for this account. Also after its end: the phone may still have the picture under that address, and the plain one never opens. */
export function viewOf(url: string, account: string | null): string { const e = links.get(url); return e && e.account === account ? e.signed : url; }
/** Is this a file that only opens for this viewer? */
export const isNarrow = (url: string, account: string | null): boolean => links.get(url)?.account === account && links.has(url);
/** Video and sound ask for more of the file while they play, long after a link's end, and a new address starts them again: they keep the plain one and say who asks (clipSource). */
export const plays = (url: string): boolean => /\.(mp4|mov|m4v|webm|mp3|m4a|aac|wav|ogg|opus)(?:[?#]|$)/i.test(url);
export function clearViews(): void { links.clear(); }
export const _size = () => links.size;
