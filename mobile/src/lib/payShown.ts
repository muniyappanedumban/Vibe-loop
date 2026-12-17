// Owner 17 Dec (REST_23 Z2): nothing about payment is seen unless the admin switched that kind on for this person.
// The server works it out (main switch, switch of the kind, place, plan, person) and sends the open kinds in /app-config: pay.shown.
// A kind that isn't in the list, an old server or no answer yet = not shown. The server refuses a closed kind as well.
// Never behind this: receipts and tax invoices, refunds, what was already paid and until when, stopping a renewal, money LoopVib owes.
import { t as $t, useConfig } from './config';
import { payShown, payShownAny, type PayKind } from './payKinds';
export * from './payKinds';

/** For a screen: is this kind of payment shown to this person? A list = one of them is enough. */
export const usePayShown = (kind: PayKind | readonly PayKind[]): boolean => useConfig(s => (typeof kind === 'string' ? payShown(s.cfg, kind) : payShownAny(s.cfg, kind)));
/** The same outside a component. */
export const payShownNow = (kind: PayKind): boolean => payShown(useConfig.getState().cfg, kind);
/** Cash at the door, to the driver or to the helper: a list of its own (pay.cash), OFF at the start. No list = not shown. */
export const useCash = (what: 'delivery' | 'driver' | 'helper'): boolean => useConfig(s => { const l = (s.cfg as any)?.pay?.cash; return Array.isArray(l) && l.some((x: any) => x?.what === what); });
/** The words on every button that starts a payment: "Pay ₹…", always with the amount. */
export const payTitle = (amount: string): string => `${$t('app.lib.payShown.pay', 'Pay')} ${amount}`;
