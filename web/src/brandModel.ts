// L347 BrandSwitch (adworks.brandSwitch, OFF): a business with several brands (backend business_brands.py) picks the brand it is working
// on; the campaign list shows that brand's campaigns and a new campaign starts with it. Kept per browser only (a convenience): the
// server still checks every brandId (business_brands.check), so a stale choice can never borrow a brand. Pure; test/brandModel.test.ts.
type F = Record<string, unknown> | null | undefined;
export const brandSwitchOn = (f: F) => f?.['adworks.brandSwitch'] === true;
export const ALL = '';      // every brand, and campaigns under the business's own name
const KEY = 'vl.adsBrand';
export function savedBrand(store: Pick<Storage, 'getItem'> | null | undefined = globalThis.localStorage): string {
  try { return store?.getItem(KEY) ?? ALL; } catch { return ALL; }
}
export function saveBrand(id: string, store: Pick<Storage, 'setItem' | 'removeItem'> | null | undefined = globalThis.localStorage): void {
  try { if (id) store?.setItem(KEY, id); else store?.removeItem(KEY); } catch { /* a private window: the choice lasts this page only */ }
}
/** The brand to work on: the saved one while it is still an active brand of this business, else all. */
export const current = (saved: string, active: { id: string }[]) => active.some(b => b.id === saved) ? saved : ALL;
export const byBrand = <T extends { creative?: Record<string, unknown> | null }>(cs: T[], brand: string): T[] =>
  brand === ALL ? cs : cs.filter(c => (c.creative?.brandId ?? '') === brand);
