// The kinds of payment, as the server names them on an order (money_pauses.KINDS and the new ones of REST_23 Z). Pure, for tests.
export const PAY_KINDS = ['subscription', 'membership', 'product', 'shop', 'tip', 'gift', 'ad_topup', 'coaching', 'service', 'ticket', 'shop_order', 'shop_fee', 'shop_wallet', 'shop_banner',
  'lift_fee', 'booking', 'apply_fee', 'rji', 'myday', 'brief', 'early', 'join_fee', 'join_second', 'edition_fee'] as const;
export type PayKind = typeof PAY_KINDS[number];
type HasPay = { pay?: { shown?: unknown } | null } | null | undefined;
export const payShown = (cfg: unknown, kind: PayKind): boolean => { const l = (cfg as HasPay)?.pay?.shown; return Array.isArray(l) && l.includes(kind); };
export const payShownAny = (cfg: unknown, kinds: readonly PayKind[]): boolean => kinds.some(k => payShown(cfg, k));
// Lists of rows ask sectionOn(route) outside a component: the config store tells it here which kinds are open (as lib/sides does for Glow and Hush).
let now: unknown = null;
export const setPayShown = (cfg: unknown) => { now = cfg; };
export const payRouteShown = (kinds: readonly PayKind[] | null): boolean => !kinds || payShownAny(now, kinds);
// What a person always sees, also while payments are off: receipts, refunds, what was paid, money owed. The admin can hide a page (a second yes there);
// an answer without the list hides nothing. Hidden is never deleted: help, my data and the staff pages still give it.
export type PaySee = 'receipts' | 'refunds' | 'paid' | 'owed';
export const paySees = (cfg: unknown, what: PaySee): boolean => { const l = (cfg as { pay?: { see?: unknown } | null } | null | undefined)?.pay?.see; return !Array.isArray(l) || l.includes(what); };
export const payRouteSeen = (what: PaySee): boolean => paySees(now, what);
