// The pure part of Google Play payment (no React Native), so it is tested on node.
export type PlayItem = { item: string; name: string; product: string; base: string };
export type PlayPrice = { product: string; base: string; price: string; period: string; currency?: string };
export type PlayMine = { item: string; name: string; state: string; until: number; renewsItself: boolean; test?: boolean; manageUrl: string };
export type Owned = { token: string; products: string[]; waiting: boolean };

/** Only what our server sells AND Google has a price for, in rupees. The price on the button is always Google's own words. */
export const onSale = (items: PlayItem[], prices: PlayPrice[], kind: 'plan' | 'rji'): (PlayItem & { price: string; period: string })[] => items.filter(i => i.item.startsWith(`${kind}:`)).flatMap(i => {
  const p = prices.find(x => x.product === i.product && x.base === i.base); return p && (!p.currency || p.currency === 'INR') ? [{ ...i, price: p.price, period: p.period }] : [];
});
/** Google writes periods as P1M, P1Y, P4W. */
export function periodWords(p: string): { n: number; unit: 'day' | 'week' | 'month' | 'year' } | null {
  const m = /^P([1-9]\d{0,2})([DWMY])$/.exec(p); return m ? { n: Number(m[1]), unit: ({ D: 'day', W: 'week', M: 'month', Y: 'year' } as const)[m[2] as 'D' | 'W' | 'M' | 'Y'] } : null;
}
/** Which purchases on this phone the server should look at: all of them the first time, then only the ones it hasn't answered. */
export const toTell = (owned: Owned[], told: ReadonlySet<string>): string[] => [...new Set(owned.map(o => o.token))].filter(t => !!t && !told.has(t));
/** How a plan paid there stands. */
export const standing = (m: Pick<PlayMine, 'state' | 'renewsItself'>): 'waiting' | 'hold' | 'grace' | 'renews' | 'ends' => (m.state === 'pending' ? 'waiting' : m.state === 'hold' || m.state === 'paused' ? 'hold' : m.state === 'grace' ? 'grace' : m.renewsItself ? 'renews' : 'ends');
