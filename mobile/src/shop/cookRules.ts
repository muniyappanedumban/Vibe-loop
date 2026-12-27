// What will you cook (shopCookFor): what is ticked at first, and the sum of what is ticked. No React.
export type CookLine = { part: number; productId: string; variantId: string | null; name: string; size: string; price: number; qty: number; most: number; sized: boolean; short: boolean; exact: boolean; picture: string | null };
export type CookStore = { id: string; name: string; open: boolean; km: number | null; found: number; of: number; lines: CookLine[] };
export type Took = Record<number, { on: boolean; qty: number }>;
/** Only a product that is exactly the ingredient is ticked by itself. */
export const startOf = (s: CookStore): Took => Object.fromEntries(s.lines.map(l => [l.part, { on: l.exact, qty: l.qty }]));
export const amountOf = (s: CookStore, took: Took): { n: number; sum: number } => s.lines.reduce((a, l) => (took[l.part]?.on ? { n: a.n + 1, sum: a.sum + l.price * took[l.part].qty } : a), { n: 0, sum: 0 });
