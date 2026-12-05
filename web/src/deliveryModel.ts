// Pure part of delivery.tsx (test/delivery.test.ts).
export type Delivery = { totals: Record<'won' | 'outranked' | 'freqCapped' | 'pacedOut' | 'belowFloor', number> & { cantPay?: number } | null; auctions: number | null; winRate: number | null; tips: string[]; note: string };
export const deliveryOn = (f: Record<string, unknown> | null | undefined) => f?.adsDelivery === true;
export function deliveryRows(d: Delivery): { label: string; value: string; note?: string }[] {
  if (!d.totals || d.auctions == null) return [];   // too few to show: only the tip
  const n = (x: number) => x.toLocaleString('en-IN');
  return [{ label: 'Auctions entered', value: n(d.auctions), note: d.winRate == null ? undefined : `won ${(d.winRate * 100).toFixed(1)}%` }, { label: 'Won', value: n(d.totals.won) }, { label: 'Outranked', value: n(d.totals.outranked) },
    { label: 'Budget being spread', value: n(d.totals.pacedOut) }, { label: 'Seen often enough', value: n(d.totals.freqCapped) }, { label: 'Bid under the minimum', value: n(d.totals.belowFloor) },
    ...(d.totals.cantPay ? [{ label: 'Not enough money for a result', value: n(d.totals.cantPay) }] : [])];
}
