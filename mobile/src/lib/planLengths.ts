// One plan sold for a month, three months and a year (server plan_terms.planLengths, OFF): each length is a plan of its own with its own price; `of` says which plan it belongs to.
// No imports of the app: test/planLengths.test.ts.
export type Long = 'month' | 'quarter' | 'year';
export const LONGS: readonly Long[] = ['month', 'quarter', 'year'];
export type Sold = { id: string; period: string; of?: string; perMonth?: string; less?: number; price?: { amount: number; display: string } | null };

/** The lengths people can choose between, in one order. Fewer than two: nothing to choose, every plan stays a card as before. */
export const longsOf = (plans: Sold[]): Long[] => { const has = new Set(plans.filter(p => p.of).map(p => p.period)); const l = LONGS.filter(k => has.has(k)); return l.length > 1 ? l : []; };

/** One card for each plan: in the chosen length, or the nearest one there is. Plans without lengths stay as they are, all in their old order. */
export function cards<P extends Sold>(plans: P[], long: Long | null): P[] {
  if (!long || !longsOf(plans).length) return plans;
  const seen = new Set<string>(), out: P[] = [], far = (p: P) => { const i = LONGS.indexOf(p.period as Long); return i < 0 ? 9 : Math.abs(i - LONGS.indexOf(long)); };
  for (const p of plans) { const key = p.of; if (!key) { out.push(p); continue; } if (seen.has(key)) continue; seen.add(key); out.push(plans.filter(x => x.of === key).sort((a, b) => far(a) - far(b))[0]); }
  return out;
}

/** The prices of the My Day plan as the server sends them: only what has a price. The yearly price loses the admin's discount, as at the checkout (my_day.plan_price). */
export const dayPrices = (p: { month?: number; quarter?: number; year?: number; discountPct?: number }): { long: Long; amount: number }[] =>
  LONGS.map(long => { const n = Math.trunc(Number(p[long] ?? 0)) || 0; return { long, amount: long === 'year' ? n - Math.floor((n * (p.discountPct ?? 0)) / 100) : n }; }).filter(x => x.amount > 0);
/** A price somebody typed in rupees, in paise: whole paise only, never a guess. null: not a price. */
export const typedPaise = (s: string): number | null => { const m = /^(\d{1,5})(?:\.(\d{1,2}))?$/.exec(s.trim()); return m ? Number(m[1]) * 100 + Number((m[2] ?? '').padEnd(2, '0')) : null; };
