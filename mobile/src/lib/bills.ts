// Bills (REST_23 Z3; server: transactions.py): the pure parts, tested in test/bills.test.ts.
export type State = 'paid' | 'refunded' | 'failed' | 'waiting' | 'received';
export type Can = { file: boolean; photo: boolean; send: boolean; auto: boolean };
export type Pay = { id: string; kind: string; what: string; state: State; amount: number | null; currency: string; at: number; test: boolean; hasBill: boolean; open: { screen: string; id: string } | null };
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
