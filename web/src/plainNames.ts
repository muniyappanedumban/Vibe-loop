// Plain names on this website, from the ONE shared list (server: GET /plain-names, file backend/app/data/plain_names.json; the app's copy
// is mobile/src/lib/lexicon.ts). Shown while the server's Skyline switch is on, as in the app. The same file is used by the admin panel,
// the Ads website and the landing site (mobile/test/plainNamesShared.test.ts keeps the three equal): the pages are written with the
// coined names, and this swaps them where they are shown, so no page keeps a list of its own.
export type PlainList = { names: Record<string, string>; inText: string[] };

const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const rxOf = new WeakMap<PlainList, RegExp | null>();
/** The listed coined words change wherever they stand; a coined name of several words changes as a whole label. Pure. */
export function plainText(s: string, list: PlainList): string {
  if (!s) return s;
  const t = s.trim();
  // A page is not a list of labels: a cell that says "You", "Updates" or "Rename" is plain English here, so a one-word everyday entry is left alone.
  if (t && Object.prototype.hasOwnProperty.call(list.names, t) && (t.includes(' ') || list.inText.includes(t))) return s.replace(t, list.names[t]);
  let rx = rxOf.get(list);
  if (rx === undefined) { rx = list.inText.length ? new RegExp(`\\b(${list.inText.map(esc).join('|')})\\b`, 'g') : null; rxOf.set(list, rx); }
  return rx ? s.replace(rx, w => list.names[w] ?? w) : s;
}

const SKIP = new Set(['SCRIPT', 'STYLE', 'TEXTAREA', 'INPUT', 'CODE', 'PRE', 'NOSCRIPT']);
const ATTRS = ['title', 'placeholder', 'aria-label', 'alt'];
const kept = (n: Node | null): boolean => { for (let e = n instanceof Element ? n : n?.parentElement ?? null; e; e = e.parentElement) if (SKIP.has(e.tagName) || (e as HTMLElement).isContentEditable || e.hasAttribute('data-keep-names')) return true; return false; };

/** What people typed, code, and anything marked data-keep-names stay as written. */
function swapIn(root: Node, list: PlainList) {
  const text = (n: Node) => { const v = n.nodeValue ?? ''; const w = plainText(v, list); if (w !== v && !kept(n)) n.nodeValue = w; };
  const attrs = (e: Element) => { for (const a of ATTRS) { const v = e.getAttribute(a); if (v) { const w = plainText(v, list); if (w !== v && !kept(e)) e.setAttribute(a, w); } } };
  if (root.nodeType === 3) { text(root); return; }
  if (!(root instanceof Element)) return;
  attrs(root); root.querySelectorAll(ATTRS.map(a => `[${a}]`).join(',')).forEach(attrs);
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); for (let n = w.nextNode(); n; n = w.nextNode()) text(n);
}

let started = false;
/** Ask the server once; when the switch is on, show plain names now and for everything drawn later. Fails closed: no answer, no change. */
export async function startPlainNames(apiBase: string): Promise<boolean> {
  if (started || typeof document === 'undefined') return false;
  started = true;
  let list: PlainList | null = null;
  try { const r = await fetch(`${apiBase.replace(/\/$/, '')}/plain-names`, { credentials: 'omit' }); const j = r.ok ? await r.json() : null; if (j?.on === true && j.names && Array.isArray(j.inText)) list = { names: j.names, inText: j.inText }; } catch { /* offline: as written */ }
  if (!list) return false;
  const L = list;
  swapIn(document.body, L); document.title = plainText(document.title, L);
  new MutationObserver(ms => { for (const m of ms) { if (m.type === 'characterData') swapIn(m.target, L); else if (m.type === 'attributes') swapIn(m.target, L); else m.addedNodes.forEach(n => swapIn(n, L)); } })
    .observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTRS });
  const head = document.querySelector('title'); if (head) new MutationObserver(() => { const w = plainText(document.title, L); if (w !== document.title) document.title = w; }).observe(head, { childList: true, characterData: true, subtree: true });
  return true;
}
