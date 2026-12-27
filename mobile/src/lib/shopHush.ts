// Ordering in a store's Hush chat (shopInHush, OFF; server shop_hush.py). Plain rules only.
export type HushItem = { id: string; name: string; picture: string | null; price: number | null; was: number | null; stock: number | null; wait: string | null; way: 'quick' | 'standard' | 'online'; storeOpen: boolean; opensAt: string | null; kind: string | null; /** how many sizes it has */ sizes: number };
export type Step = { state: string; at: number };
export type RowRef = { type: 'shop'; k: 'row'; store: { id: string; name: string }; items: HushItem[]; mine: boolean };
export type OrderRef = { type: 'shop'; k: 'order'; store: { id: string; name: string }; order: string; part: string; number: string; total: number; state: string; collect: boolean; side: 'buyer' | 'store'; lines: { name: string; variant: string | null; qty: number }[]; more: number; steps: Step[] };
export type HushRoom = { store: { id: string; name: string }; side: 'buyer' | 'store'; open: boolean; opensAt: number | null; cart: { count: number; total: number; others: boolean } | null; order: { order: string; part: string } | null };

/** Only a card this app knows and this reader may see. Anything else is read as its words. */
export const isShopCard = (r: any): r is RowRef | OrderRef => !!r && typeof r === 'object' && r.type === 'shop' && !r.gone && ((r.k === 'row' && Array.isArray(r.items) && r.items.length > 0) || (r.k === 'order' && Array.isArray(r.steps) && Array.isArray(r.lines) && typeof r.part === 'string'));
/** Where the order opens: the buyer's own page, or the store's page of the same order. */
export const orderPage = (r: Pick<OrderRef, 'side' | 'order' | 'part' | 'store'>): { name: string; params: Record<string, string> } => (r.side === 'buyer' ? { name: 'ShopOrder', params: { id: r.order } } : { name: 'ShopStoreOrder', params: { id: r.store.id, part: r.part } });
/** After "Order": with goods of other stores in the cart the whole cart is shown first, so nothing is paid unseen. */
export const payPage = (stores: number): 'ShopCart' | 'ShopCheckout' => (stores > 1 ? 'ShopCart' : 'ShopCheckout');
/** How many are in the cart afterwards. Add: on top of what is there. Order: this many, never less than what is there already. */
export const newQty = (had: number, want: number, go: boolean, stock: number | null): number => Math.min(stock ?? 999, 999, go ? Math.max(had, want) : had + want);
export const toggle = (ids: string[], id: string, most: number): string[] => (ids.includes(id) ? ids.filter(x => x !== id) : ids.length >= most ? ids : [...ids, id]);
