/** Customer lists (features.adsCustomerList, OFF): phones and e-mails are scrambled (SHA-256) in this browser; only the scrambled
 *  values are sent. The same rules as the server's match: e-mail trimmed and in small letters, phone the last 10 digits. */
export function normalise(line: string): string | null {
  const s = line.trim(); if (!s) return null;
  if (s.includes('@')) return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(s) ? s.toLowerCase() : null;
  const d = s.replace(/\D/g, ''); return d.length >= 10 ? d.slice(-10) : null;
}
export function entries(text: string): { ok: string[]; bad: number } {
  const ok = new Set<string>(); let bad = 0;
  for (const part of text.split(/[\n,;\t]+/)) { if (!part.trim()) continue; const n = normalise(part); if (n) ok.add(n); else bad++; }
  return { ok: [...ok], bad };
}
export async function sha256(s: string): Promise<string> {
  const b = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s));
  return [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, '0')).join('');
}
export type CList = { id: string; name: string; matched: number | null; fewerThan: number | null; deletesAt: number };
export const countText = (l: CList) => l.matched != null ? `${l.matched.toLocaleString('en-IN')} matched` : `Fewer than ${l.fewerThan} matched`;
