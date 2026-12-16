// Prices a creator types for brands, and what may be done with a quotation (backend creator_deals.py). No money moves here.
export type QState = 'draft' | 'sent' | 'agreed' | 'declined' | 'withdrawn' | 'ended';
export type Quote = { id: string; mine: boolean; other: { id: string; name: string; handle: string }; brand: string; lines: { what: string; pricePaise: number }[]; totalPaise: number; due: string; usage: string; terms: string; state: QState; until: number; at: number; text: string; fp: string; byAgency: boolean };
export type TypedLine = { what: string; price: string };
/** "5,000" or "₹5000.50" in paise; null when it is not an amount. */
export function paiseOf(s: string): number | null {
  const m = /^(\d{1,8})(?:\.(\d{1,2}))?$/.exec(s.replace(/[₹,\s]/g, '')); return m ? +m[1] * 100 + +(m[2] ?? '').padEnd(2, '0') : null;
}
/** The lines as the server wants them, or null while something is missing. A wholly empty line is left out. */
export function linesOf(rows: TypedLine[], priceOptional: boolean): { what: string; pricePaise: number | null }[] | null {
  const out: { what: string; pricePaise: number | null }[] = [];
  for (const r of rows) {
    const what = r.what.trim(), price = r.price.trim(); if (!what && !price) continue;
    const p = price ? paiseOf(price) : null;
    if (what.length < 2 || (price && p === null) || (!price && !priceOptional)) return null;
    if (priceOptional && p !== null && p < 100) return null;
    out.push({ what, pricePaise: p });
  }
  return out;
}
export const typed = (l: { what: string; pricePaise: number | null }[]): TypedLine[] => l.map(x => ({ what: x.what, price: x.pricePaise == null ? '' : String(x.pricePaise / 100) }));
export const total = (l: { pricePaise: number | null }[]) => l.reduce((n, x) => n + (x.pricePaise ?? 0), 0);
export const canAnswer = (q: Quote) => !q.mine && q.state === 'sent';
export const canSend = (q: Quote) => q.mine && q.state === 'draft';
export const canWithdraw = (q: Quote) => q.mine && (q.state === 'draft' || q.state === 'sent');
/** A quotation can be written again until it is agreed. */
export const canRewrite = (q: Quote) => q.mine && q.state !== 'agreed';
