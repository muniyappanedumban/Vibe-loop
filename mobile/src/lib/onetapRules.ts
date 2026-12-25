// Words and rules of OneTap orders. Nothing here guesses: an unknown result is called unknown, and no connection is said plainly.
import { count } from './plural';
export type OneTapOrder = { id: string; app: string; state: string; total: number | null; currency: string; ref: string | null; at: number; updatedAt: number; text?: string | null; /** the person's own link to follow it */ url?: string | null };
// R111: no company name in the app; a partner app's display name comes from the server (OurApps / GET /apps/family name), never hard-coded.
// Partner ids are 'food' and 'ride' (vibeloop8 0cbb0a25f); the name is the admin's onetap.partners.<id>.name from GET /onetap/status.
const DEFAULT_NAME: Record<string, string> = { food: 'Food partner', ride: 'Ride partner' };
export const nameOf = (app: string, serverName?: string | null) => serverName || DEFAULT_NAME[app] || app;
/** The names from /onetap/status, as a lookup. */
export const namesFrom = (apps: { app: string; name?: string | null }[] | null | undefined): Record<string, string> => Object.fromEntries((apps ?? []).filter(a => a?.name).map(a => [a.app, String(a.name)]));
const STATE: Record<string, string> = { placed: 'Placed', accepted: 'Accepted', on_the_way: 'On the way', done: 'Finished', cancelled: 'Cancelled', refused: 'Not placed', delivered: 'Delivered', link: 'Follow it there' };
export const stateWord = (s: string) => (Object.hasOwn(STATE, s) ? STATE[s] : '') || 'Result not known yet';
export const isOver = (s: string) => s === 'done' || s === 'cancelled' || s === 'refused' || s === 'delivered' || s === 'link';
/** Only an order whose result isn't final may be asked about, and only while the other app is connected. */
export const mayAsk = (o: OneTapOrder, connected: boolean) => connected && !isOver(o.state);
export const mayForget = (o: OneTapOrder) => isOver(o.state);
export function orderLine(n: number, unknown: number): string {
  const a = n === 0 ? 'No orders or rides yet' : count(n, 'order or ride', 'orders and rides');
  return unknown ? `${a}. ${unknown} with a result that isn't known yet` : a;
}
/** Money only in the currency the other app named; no amount, no text. Minor units of INR; another currency is shown with its code. */
export function total(o: Pick<OneTapOrder, 'total' | 'currency'>): string {
  if (typeof o.total !== 'number' || !Number.isFinite(o.total) || o.total < 0) return '';
  const v = (o.total / 100).toFixed(2);
  return o.currency === 'INR' ? `₹${v}` : o.currency ? `${o.currency} ${v}` : '';
}
/** Pages are added to the end; a row seen again keeps its first place and takes the newer content. */
export function addPage(old: OneTapOrder[], more: OneTapOrder[]): OneTapOrder[] {
  const by = new Map(old.map(o => [o.id, o])); for (const o of more) by.set(o.id, o);
  return [...by.values()];
}
