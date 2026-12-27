// Orders that ring: the rules, no phone (test/orderRing.test.ts).
export type Ring = { id: string; what: 'order' | 'job' | 'lift' | 'call'; route: string; params: Record<string, unknown>; until: number };
/** The one to show: still ringing, and the one that ends first. */
export const nowRinging = (l: Ring[], now: number): Ring | null => l.filter(r => r.until > now).sort((a, b) => a.until - b.until)[0] ?? null;
export const ringLeft = (r: Ring, now: number) => { const s = Math.max(0, Math.ceil((r.until - now) / 1000)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };
