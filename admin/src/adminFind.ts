/* Admin search words (owner 20 Dec): a search for a task finds its page. Action words are dropped ("disable Flicks" finds Flicks),
   a few plain synonyms are added ("money" also finds finance), and one wrong letter is forgiven in words of four letters or more.
   Only matching here: what a person may see is still decided by the server and by PAGE_PERM. */
const ACTIONS = new Set(['disable', 'enable', 'turn', 'on', 'off', 'switch', 'open', 'show', 'find', 'go', 'to', 'the', 'a', 'set', 'change', 'edit', 'manage', 'how', 'where', 'is', 'my', 'stop', 'start']);
const SAME: string[][] = [
  ['money', 'finance', 'payment', 'payments', 'pay'], ['refund', 'refunds', 'return'], ['maintenance', 'emergency', 'closed'],
  ['driver', 'drivers', 'rider', 'delivery'], ['ad', 'ads', 'advert', 'campaign', 'campaigns'], ['user', 'users', 'account', 'accounts', 'people', 'member'],
  ['switch', 'feature', 'features', 'flag'], ['log', 'logs', 'audit', 'history'], ['ban', 'suspend', 'suspension', 'block'], ['shop', 'store', 'seller', 'sellers', 'order', 'orders'],
  ['raji', 'assistant', 'help'], ['map', 'maps', 'location'], ['plan', 'plans', 'subscription', 'subscriptions'], ['ticket', 'tickets', 'support', 'complaint'],
];

/** The words to look for, each with the words that mean the same. Empty when the query was only action words. */
export function findWords(q: string): string[][] {
  const ws = q.toLowerCase().split(/[^\p{L}\p{N}_.#-]+/u).filter(w => w && !ACTIONS.has(w));
  return ws.map(w => [w, ...(SAME.find(g => g.includes(w)) ?? []).filter(x => x !== w)]);
}

function near(a: string, b: string): boolean {      // one letter added, dropped, changed or two swapped
  if (Math.abs(a.length - b.length) > 1) return false;
  let i = 0; while (i < a.length && a[i] === b[i]) i++;
  if (i === a.length && i === b.length) return true;
  const ra = a.slice(i + 1), rb = b.slice(i + 1);
  return ra === rb || a.slice(i) === rb || ra === b.slice(i) || (a[i] === b[i + 1] && a[i + 1] === b[i] && a.slice(i + 2) === b.slice(i + 2));
}

/** True when every looked-for word (or one with the same meaning) is in the text, as part of a word or one letter off. */
export function matches(q: string, ...text: (string | number | null | undefined)[]): boolean {
  const want = findWords(q); if (!want.length) return false;
  const hay = text.join(' ').toLowerCase(); const words = hay.split(/[^\p{L}\p{N}_.#-]+/u);
  return want.every(alts => alts.some(w => hay.includes(w) || (w.length >= 4 && words.some(x => near(w, x)))));
}

/* Saved and recent admin searches: kept only in this browser, words only (no results), at most 8 each; Clear empties both. */
type Store = { getItem(k: string): string | null; setItem(k: string, v: string): void; removeItem(k: string): void };
const RECENT = 'lv.admin.recentSearches', SAVED = 'lv.admin.savedSearches';
const read = (s: Store, k: string): string[] => { try { const v = JSON.parse(s.getItem(k) ?? '[]'); return Array.isArray(v) ? v.filter(x => typeof x === 'string').slice(0, 8) : []; } catch { return []; } };
const put = (s: Store, k: string, q: string) => { const w = q.trim(); if (!w || w.length > 80) return; try { s.setItem(k, JSON.stringify([w, ...read(s, k).filter(x => x !== w)].slice(0, 8))); } catch { /* private mode */ } };
export const searches = (s: Store) => ({ recent: read(s, RECENT), saved: read(s, SAVED) });
export const noteSearch = (s: Store, q: string) => put(s, RECENT, q);
export const saveSearch = (s: Store, q: string) => put(s, SAVED, q);
export const clearSearches = (s: Store) => { try { s.removeItem(RECENT); s.removeItem(SAVED); } catch { /* private mode */ } };
