// Bills (REST_23 Z3; server: transactions.py): the pure parts, tested in test/bills.test.ts.
export type State = 'paid' | 'refunded' | 'failed' | 'waiting' | 'received';
export type Can = { file: boolean; photo: boolean; send: boolean; auto: boolean };
export type Pay = { id: string; kind: string; what: string; state: State; amount: number | null; currency: string; at: number; test: boolean; hasBill: boolean; open: { screen: string; id: string } | null; /** what became of it (paySay.ts) */ phase?: string | null; /** paid with service credits: shown, not counted */ credits?: boolean };
export type Pays = { items: Pay[]; next: string | null; kinds: { id: string; name: string }[]; totals: Partial<Record<State, number>> | null; can: Can; auto: boolean };
export type Format = 'pdf' | 'png';
/** own: for the person's own papers, with the order number. share: for somebody else, without it. */
export const billPath = (id: string, format: Format, copy: 'own' | 'share'): string => `/me/transactions/${encodeURIComponent(id)}/file?format=${format}&copy=${copy}`;
export const billName = (id: string, format: Format): string => `loopvib-bill-${id.replace(/[^\w-]/g, '-')}.${format}`;
export const listPath = (f: { month?: string | null; state?: State | null; kind?: string | null; q?: string; before?: string | null }): string => {
  const p = ([['month', f.month], ['state', f.state], ['kind', f.kind], ['q', f.q?.trim()], ['before', f.before]] as const).filter(x => x[1]).map(([k, v]) => `${k}=${encodeURIComponent(v!)}`);
  return `/me/transactions${p.length ? `?${p.join('&')}` : ''}`;
};
/** How it may go to a chat. An encrypted chat takes a photo encrypted on this phone; anything else there is stopped or asked about by the chat itself (sealGate). */
export const billWay = (sealed: 'v3' | 'box' | null, format: Format, sealedPhotos: boolean): 'sealed' | 'chat' => (sealed === 'box' && format === 'png' && sealedPhotos ? 'sealed' : 'chat');
/** A chat that takes no words from this person (LoopVib's own, an announcement group) isn't offered. */
export const takesBills = (c: { request?: unknown; canPost?: boolean }): boolean => !c.request && c.canPost !== false;
/** Where the button under LoopVib's message leads: the store's order, the payment's own page, or the older pages while the new one is off. */
export const billPage = (ref: { bill?: string; order?: string }, on: boolean): { name: string; params: Record<string, string> } => { const id = ref.bill ?? ''; return ref.order ? { name: 'ShopOrder', params: { id: ref.order } } : on ? { name: 'Transaction', params: { id } } : id.startsWith('ord_') ? { name: 'MyReceipt', params: { oid: id } } : { name: 'Payments', params: {} }; };
/** txLines (OFF): the lines of one payment as the server keeps them. A line it doesn't know isn't there. */
export type Detail = { at: number; lines: { key: string; name: string; amount: number }[]; gst: { tax: number; taxable: number; cgst?: number; sgst?: number; igst?: number; rateBps?: number | null } | null; way: string | null; ref: string | null; number: string | null;
  /** who paid, who got it (our own UPI ID only), the payer's bank number, and what happened when; an older server doesn't send them */
  by?: { name: string; handle: string }; to?: { name: string; upiId: string | null } | null; utr?: string | null; checking?: boolean; steps?: { key: string; at: number | null; amount?: number }[] };
type Tr = (k: string, en: string) => string;
/** The words of a cost line: our own for the kinds we know, the server's name for the rest. Nothing is added or worked out here. */
export const lineName = (l: { key: string; name: string }, t: Tr): string => (({ goods: t('app.pay.l_goods', 'Price'), item: l.name, offer: t('app.pay.l_offer', 'Discount'), packing: t('app.pay.l_packing', 'Packing'), delivery: t('app.pay.l_delivery', 'Delivery fee'), courier: t('app.pay.l_courier', 'Courier'), fee: t('app.pay.l_fee', 'Platform fee'), refund: t('app.pay.l_refund', 'Money back') } as Record<string, string>)[l.key] || l.name || t('app.pay.l_other', 'Other'));
/** What happened, in our words. A step this app doesn't know is left out. "checking" never reads as paid. */
export const stepRows = (d: Pick<Detail, 'steps'>, t: Tr): { key: string; say: string; at: number | null; amount?: number; good: boolean }[] => {
  const W: Record<string, string> = { started: t('app.pay.s_started', 'Payment started'), sent: t('app.pay.s_sent', 'You sent the bank number (UTR)'), checking: t('app.pay.s_checking', 'We are looking for it in the bank. It isn’t confirmed yet'), not_found: t('app.pay.s_not_found', 'Not found in the bank'),
    paid: t('app.pay.s_paid', 'Payment confirmed'), failed: t('app.pay.s_failed', 'Payment failed'), voided: t('app.pay.s_voided', 'Payment cancelled'), refund_asked: t('app.pay.s_refund_asked', 'Refund started'), refunded: t('app.pay.s_refunded', 'Money sent back') };
  return (d.steps ?? []).filter(s => W[s.key]).map(s => ({ key: s.key, say: W[s.key], at: s.at, ...(s.amount ? { amount: s.amount } : {}), good: !['checking', 'not_found', 'failed', 'voided'].includes(s.key) }));
};
/** GST rows: CGST and SGST, or IGST, when the bill names them; else the one sum the bill gives. */
export const gstRows = (g: Detail['gst'], t: Tr): [string, number][] => !g || !g.tax ? [] : g.igst ? [[t('app.pay.igst', 'IGST'), g.igst]] : g.cgst || g.sgst ? [[t('app.pay.cgst', 'CGST'), g.cgst ?? 0], [t('app.pay.sgst', 'SGST'), g.sgst ?? 0]] : [[t('app.pay.gst_in', 'GST in it'), g.tax]];
