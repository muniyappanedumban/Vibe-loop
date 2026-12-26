// WorthIt on the app's side: what was stated by the poster, compared as stated. Nothing here knows a price or opens anything by itself.
import { create } from 'zustand';
import type { Item } from './worthitRules';
import { count } from './plural';

export type Product = { name: string; url: string | null; host: string | null; code: string | null; facts: { key: string; value: string }[]; at: number };
export type Reviews = { avg: number | null; count: number; items: { id: string; rating: number; text: string; gifted: boolean; at: number; author: { id: string; handle: string; name: string } | null }[] };

/** "5,000 mAh" -> 5000, "mAh". Only one number at the start counts; "5-6 hours", "1/2" and "v2" aren't a number anybody can compare. */
export function factNumber(text: string): { value: number; unit: string } | null {
  const m = /^\s*(\d{1,3}(?:,\d{2,3})+|\d+)(\.\d+)?\s*(.*?)\s*$/.exec(text); if (!m) return null;
  const unit = m[3]; if (/[\d/–—-]/.test(unit) || unit.length > 12) return null;
  const value = Number(m[1].replace(/,/g, '') + (m[2] ?? '')); return Number.isFinite(value) ? { value, unit: unit.toLowerCase() } : null;
}
export const toItem = (id: string, p: Pick<Product, 'name' | 'facts'>): Item => ({ id, name: p.name,
  facts: p.facts.flatMap(f => { const n = factNumber(f.value); return n ? [{ key: f.key.trim().toLowerCase(), ...n }] : []; }) });
/** Facts every one of them states as a number in one unit: only these can be asked about. */
export function shared(items: Item[]): string[] {
  if (items.length < 2) return []; const one = (i: Item, k: string) => i.facts.filter(f => f.key === k);
  return [...new Set(items[0].facts.map(f => f.key))].filter(k => items.every(i => one(i, k).length === 1) && new Set(items.map(i => one(i, k)[0].unit)).size === 1);
}
export const ratingLine = (r: Reviews): string => (r.avg !== null ? `${r.avg} of 5, ${r.count} reviews` : r.count === 0 ? 'No reviews yet' : `${count(r.count, 'review', 'reviews')}. An average is shown from 3 on.`);
export const NO_BEST: Record<string, string> = { few: 'Add at least two products to compare.', 'nothing chosen': 'Choose what matters to you.', missing: 'They don’t all state these facts, so there is no best.', tie: 'It’s a tie on what you chose.' };

/** Up to three to compare, in this run of the app, of the account that chose them. Nothing is kept on the phone or sent. */
export type Chosen = { id: string; name: string };
export const toggled = (list: Chosen[], p: Chosen): Chosen[] => (list.some(x => x.id === p.id) ? list.filter(x => x.id !== p.id) : list.length >= 3 ? list : [...list, p]);
export const useCompare = create<{ who: string | null; list: Chosen[]; toggle: (who: string | null, p: Chosen) => void }>()((set, get) => ({
  who: null, list: [], toggle: (who, p) => set({ who, list: toggled(get().who === who ? get().list : [], p) }) }));
export const chosenOf = (s: { who: string | null; list: Chosen[] }, who: string | null): Chosen[] => (s.who === who ? s.list : NONE);
const NONE: Chosen[] = [];
