// Permission to use a post, with the author's price: the rules of the card (components/PostTerms.tsx; server backend/app/content_licence.py). No network here.
export type Offer = { pricePaise: number; note: string; days: number };
export type Ask = Offer & { id: string; side: 'in' | 'out'; state: 'asked' | 'agreed' | 'active' | 'ended' | 'no' | 'cancelled'; postId: string; use: string; until: number | null; author: { id: string | null; name: string }; buyer: { id: string | null; name: string }; can: string[] };
export const DAYS = [30, 90, 365, 0];
/** What the author typed as the server takes it, or which part is not right yet. No most set by staff: only free. */
export function wordsOf(price: string, note: string, days: number, l: { leastPaise: number; mostPaise: number } | null, paiseOf: (s: string) => number | null): Offer | 'price' | 'note' {
  const p = price.trim() && l?.mostPaise ? paiseOf(price) : 0;
  if (p === null || (p && (!l || p < l.leastPaise || p > l.mostPaise))) return 'price';
  return note.trim().length < 5 ? 'note' : { pricePaise: p, note: note.trim(), days };
}
/** The yes goes to exactly the words on the screen; the server refuses it when they changed meanwhile. */
export const askUse = (o: Offer, use: string) => use.trim().length < 5 ? null : { pricePaise: o.pricePaise, note: o.note, days: o.days, use: use.trim() };
const K = 'app.components.PostTerms.';
export function stateWords(a: Ask, $t: (k: string, d: string) => string): string {
  const mine = a.side === 'in';
  switch (a.state) {
    case 'asked': return mine ? $t(K + 'st_asked_in', 'Waits for your answer.') : $t(K + 'st_asked_out', 'Waits for the author. You may not use the post yet.');
    case 'agreed': return mine ? $t(K + 'st_agreed_in', 'You said yes. The permission begins when you have the money.') : $t(K + 'st_agreed_out', 'The author said yes. The permission begins when the author has the money.');
    case 'active': return mine ? $t(K + 'st_active_in', 'This person may use the post.') : $t(K + 'st_active_out', 'You may use the post with these words.');
    case 'ended': return $t(K + 'st_ended', 'The time is over.');
    case 'no': return mine ? $t(K + 'st_no_in', 'You said no.') : $t(K + 'st_no_out', 'The author said no.');
    default: return $t(K + 'st_cancelled', 'Taken back.');
  }
}
