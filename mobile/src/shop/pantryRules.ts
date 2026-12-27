/** The server counts in thousandths of a unit: 1500 is 1.5 kg. */
export const amount = (n: number, unit: string): string => `${Number((n / 1000).toFixed(3))} ${unit}`;
/** "1.5" -> 1500; empty -> null; not a number or finer than a thousandth -> undefined. */
export const toMilli = (t: string): number | null | undefined => { const x = t.trim().replace(',', '.'); return !x ? null : /^\d{1,9}(\.\d{1,3})?$/.test(x) ? Math.round(Number(x) * 1000) : undefined; };
