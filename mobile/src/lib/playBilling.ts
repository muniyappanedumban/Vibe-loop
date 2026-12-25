// Google Play payment for plans (backend play_billing.py, switch playBilling OFF), only in the app from the Play Store. The phone opens Google's own page and tells our server
// what Google gave; the server asks Google and opens the plan. A browser, an iPhone, our own app file or an older app has no such payment and shows nothing.
import { Platform } from 'react-native';
import { requireOptionalNativeModule } from 'expo';
import { call } from './api';
import type { Owned, PlayItem, PlayMine, PlayPrice } from './playRule';
import { toTell } from './playRule';

const N: any = Platform.OS === 'android' && process.env.EXPO_PUBLIC_STORE === 'play' ? requireOptionalNativeModule('LoopvibPlay') : null;
export const playHere = (): boolean => !!N;
export type PlayPlans = { items: PlayItem[]; why: string | null; mine: PlayMine[] };
type Answer = { state: string; open: boolean; name: string; until: number; message: string };
const told = new Set<string>();      // purchases the server has answered in this run of the app

export const plans = () => call<PlayPlans>('GET', '/me/play/plans');
export const prices = (items: PlayItem[]): Promise<PlayPrice[]> => (N && items.length ? N.products(items.map(i => i.product)) : Promise.resolve([]));

/** One purchase, looked at by our server. A definite no isn't asked again in this run; no answer is. */
async function tell(token: string): Promise<Answer> {
  try { const a = await call<Answer>('POST', '/me/play/verify', { token }); if (a.open) told.add(token); return a; }
  catch (e: any) { if ([400, 403, 404, 409, 410].includes(e?.status)) told.add(token); throw e; }
}
/** Payments that were finished while the app was closed, or before the server could answer. Returns how many plans opened. */
export async function catchUp(): Promise<number> {
  if (!N) return 0;
  let n = 0; const mine = await (N.owned() as Promise<Owned[]>).catch(() => [] as Owned[]);
  for (const t of toTell(mine, told)) try { if ((await tell(t)).open) n++; } catch { /* asked again the next time the page opens */ }
  return n;
}
/** null: the person closed Google's page, so nothing happened. */
export async function buy(item: string): Promise<Answer | null> {
  const s = await call<{ product: string; base: string; account: string }>('POST', '/me/play/start', { item });
  const r: { state: 'bought' | 'cancelled' | 'owned'; purchases: Owned[] } = await N.buy(s.product, s.base, s.account);
  if (r.state === 'cancelled') return null;
  const got = r.purchases.length ? r.purchases : (await (N.owned() as Promise<Owned[]>)).filter(o => o.products.includes(s.product));
  if (!got.length) return null;
  return tell(got[got.length - 1].token);
}
