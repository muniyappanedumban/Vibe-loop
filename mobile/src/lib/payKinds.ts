// The kinds of payment, as the server names them on an order (money_pauses.KINDS and the new ones of REST_23 Z). Pure, for tests.
export const PAY_KINDS = ['subscription', 'membership', 'product', 'shop', 'tip', 'gift', 'ad_topup', 'coaching', 'service', 'ticket', 'shop_order', 'shop_fee', 'shop_wallet', 'shop_banner',
  'lift_fee', 'booking', 'apply_fee', 'rji', 'myday', 'brief', 'early', 'join_fee', 'join_second', 'edition_fee'] as const;
export type PayKind = typeof PAY_KINDS[number];
type HasPay = { pay?: { shown?: unknown } | null } | null | undefined;
export const payShown = (cfg: unknown, kind: PayKind): boolean => { const l = (cfg as HasPay)?.pay?.shown; return Array.isArray(l) && l.includes(kind); };
export const payShownAny = (cfg: unknown, kinds: readonly PayKind[]): boolean => kinds.some(k => payShown(cfg, k));
