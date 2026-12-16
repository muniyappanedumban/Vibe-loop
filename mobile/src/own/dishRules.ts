// The rules of a dish on a post and of an event plan (no React, so they are tested alone).
export type DishForm = { title: string; price: string; url: string }; export const NO_DISH: DishForm = { title: '', price: '', url: '' };
/** Rupees as typed to paise; null = left empty; undefined = not a price. */
export const paise = (s: string): number | null | undefined => { const t = s.trim().replace(/[₹,\s]/g, ''); if (!t) return null; if (!/^\d{1,6}(\.\d{1,2})?$/.test(t)) return undefined; const n = Math.round(Number(t) * 100); return n >= 100 ? n : undefined; };
/** What is sent, or null when there is no complete dish. */
export const dishReady = (d: DishForm): { title: string; price: number | null; url: string } | null => { const p = paise(d.price); return d.title.trim().length >= 2 && p !== undefined && /^https:\/\/\S+\.\S+$/.test(d.url.trim()) ? { title: d.title.trim(), price: p, url: d.url.trim() } : null; };
/** The bar of "who paid": never over the full length. */
export const paidPart = (paid: number, coming: number): number => (coming ? Math.min(1, paid / coming) : 0);
