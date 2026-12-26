// The store's own side: every address of the server in one place.
import { call } from '../lib/api';
import type { Hours, ComesBack, Supplier, SupplyOrder, CashLine, FeeMonth, Cooking, Ask, Item, ListRow, MoneyRow, MyStore, Person, PlanOffer, PlanUse, StoreAlerts, Role, Size, StockMove, StockRow, StoreKind, StoreOffer, StoreOrder, Today, ProductMore } from './storeTypes';

const e = encodeURIComponent; const at = (id: string, p = '') => `/shop/stores/${e(id)}${p}`;
const ask = (o: Record<string, string | null | undefined>) => { const q = Object.entries(o).filter(([, v]) => v).map(([k, v]) => `${k}=${e(v!)}`).join('&'); return q ? `?${q}` : ''; };
export type PaperRead = { readable: boolean; number: string | null; numbers: string[]; ends: string | null; fits: Record<'name' | 'pin' | 'form' | 'time', boolean | null>; says: string[] };
export type OneOrder = { key: string; source: string; sourceName: string; id: string; number: string; state: string; title: string; total: number | null; answerBy: number | null; at: number | null; next: string[]; url: string | null };
export type HelpRow = { app?: string; title: string; sub: string; to: string; params: Record<string, unknown>; price?: number | null; picture?: string | null; url?: string };
export type HelpAnswer = { say: string; rows: HelpRow[]; chips: { label: string; to: string; params: Record<string, unknown> }[]; from: string | null; person: boolean; heard?: string; speak?: { engine?: string; text?: string; lang?: string; rate?: number; url?: string } | null };
export type StorePapersJson = { papers: { paper: string; name: string; how: 'needed' | 'optional'; state: 'missing' | 'looking' | 'again' | 'ended' | 'right'; until: number | null; why: string | null; doc: string | null; ask?: string | null; due?: number | null; photo?: boolean; number?: boolean; ends?: boolean; tries?: number; second?: boolean }[]; by: string; closed: boolean; ok: boolean };
export type PantryItem = { id: string; name: string; unit: string; qty: number; low: number | null; price: number | null; supplierId: string | null; countedAt: number | null; countAgain: boolean; isLow: boolean; batches: { ends: string; qty: number; over: boolean; soon: boolean }[] };
export type PantryOne = PantryItem & { dishes: { id: string; name: string; qty: number }[]; moves: { kind: string; qty: number; left: number; cost: number | null; why: string; ends: string | null; at: number }[]; next: string | null };
export type Pantry = { items: PantryItem[]; mode: 'hand' | 'linked'; endDays: number | null; countDays: number | null; units: string[]; reasons: { id: string; name: string }[]; mayChoose: boolean };
export type PantryDish = { id: string; name: string; state: string; parts: { itemId: string; name: string; unit: string; qty: number; short: boolean }[]; off: boolean };
export type PantryWaste = { days: number; cost: number | null; withoutPrice: number; why: { id: string; name: string; times: number; cost: number | null }[]; items: { id: string; name: string; qty: number; unit: string; cost: number | null }[] };
export type SpecialDay = { id: string; area?: string; name: string; from: string; to: string; closed: boolean; hours: string[][]; services: string[]; cutoffMin: number | null; most: number | null; offers: string[] | null; notice: string };
export type StoreDays = { items: SpecialDay[]; staff: SpecialDay[]; names: { date: string; name: string }[]; services: { id: string; name: string }[] };
export type ItemBody = Partial<Omit<Item, 'id' | 'storeId' | 'state' | 'variants' | 'stock'>> & { stock?: number | null; state?: 'draft' | 'live' | 'hidden' };
export type SetupLine = { key: 'look' | 'hours' | 'area' | 'items' | 'payout'; done: boolean; waiting?: boolean; again?: boolean; to: string };
export const keep = {
  mine: () => call<{ items: MyStore[] }>('GET', '/shop/mine'),
  kinds: () => call<StoreKind[]>('GET', '/shop/store-kinds'),
  productKinds: () => call<{ id: string; name: string; icon: string; children?: { id: string; name: string }[] }[]>('GET', '/shop/kinds'),
  asks: (kind: string) => call<{ asks: Ask[]; needs: string[] }>('GET', `/shop/kinds/${e(kind)}/asks`),
  make: (b: Partial<MyStore>) => call<MyStore>('POST', '/shop/stores', b),
  change: (id: string, b: Partial<MyStore> & { again?: boolean }) => call<MyStore>('PATCH', at(id), b),
  send: (id: string) => call<MyStore>('POST', at(id, '/send'), {}),
  pause: (id: string, until?: number) => call<MyStore>('POST', at(id, '/pause'), until ? { until } : {}),
  open: (id: string) => call<MyStore>('POST', at(id, '/open'), {}),
  close: (id: string) => call<MyStore>('POST', at(id, '/close'), {}),
  today: (id: string) => call<Today>('GET', at(id, '/today')),
  days: (id: string) => call<StoreDays>('GET', at(id, '/days')),      // shopDays (OFF)
  setDay: (id: string, b: Omit<SpecialDay, 'id' | 'area'> & { id?: string }) => call<StoreDays>('PUT', at(id, '/days'), b),
  dropDay: (id: string, day: string) => call('DELETE', at(id, `/days/${e(day)}`)),
  pantry: (id: string) => call<Pantry>('GET', at(id, '/pantry')),      // shopPantry (OFF)
  pantryOne: (id: string, i: string) => call<PantryOne>('GET', at(id, `/pantry/${e(i)}`)),
  pantryNew: (id: string, b: { name: string; unit: string; qty: number | null; low: number | null; price: number | null; key: string }) => call<PantryItem>('POST', at(id, '/pantry'), b),
  pantryPatch: (id: string, i: string, b: { low: number | null }) => call<PantryItem>('PATCH', at(id, `/pantry/${e(i)}`), b),
  pantryDrop: (id: string, i: string) => call('DELETE', at(id, `/pantry/${e(i)}`)),
  pantryMove: (id: string, i: string, b: { kind: string; qty: number; key: string; cost?: number | null; endsOn?: string | null; why?: string; note?: string }) => call<PantryItem>('POST', at(id, `/pantry/${e(i)}/moves`), b),
  pantrySet: (id: string, b: { mode: string; endDays: number | null; countDays: number | null }) => call('PUT', at(id, '/pantry/settings'), b),
  pantryDishes: (id: string) => call<{ items: PantryDish[] }>('GET', at(id, '/pantry/dishes')),
  pantryDish: (id: string, pid: string, parts: { itemId: string; qty: number }[]) => call<PantryDish>('PUT', at(id, `/pantry/dishes/${e(pid)}`), { parts }),
  pantryWaste: (id: string, days: number) => call<PantryWaste>('GET', at(id, `/pantry/waste?days=${days}`)),
  pickups: (id: string) => call<{ items: (StoreOrder & { ready: boolean; waiting: boolean })[]; ready: number; late: number; hours: Hours | null }>('GET', at(id, '/pickups')),      // shopPickupPlan (OFF)
  setPickupHours: (id: string, hours: Hours | null) => call<{ hours: Hours | null }>('PUT', at(id, '/pickup-hours'), { hours }),
  setup: (id: string) => call<{ items: SetupLine[]; done: number; of: number }>('GET', at(id, '/setup')),      // shopSetupList (OFF)
  people: (id: string) => call<Person[]>('GET', at(id, '/staff')),
  setPerson: (id: string, who: string, role: Role) => call('PUT', at(id, `/staff/${e(who)}`), { role }),
  dropPerson: (id: string, who: string) => call('DELETE', at(id, `/staff/${e(who)}`)),
  products: (id: string, state: string, q: string, cursor?: string | null) => call<{ items: Item[]; total: number; next: string | null }>('GET', at(id, `/products${ask({ state, q: q.trim(), cursor })}`)),
  add: (id: string, b: ItemBody & { name: string; key: string }) => call<Item>('POST', at(id, '/products'), b),
  many: (id: string, items: ItemBody[], key: string) => call<{ items: { ok: boolean; id?: string; why?: string }[] }>('POST', at(id, '/products/many'), { items, key }, 60000),
  edit: (id: string, pid: string, b: ItemBody) => call<Item>('PATCH', at(id, `/products/${e(pid)}`), b),
  more: (id: string, pid: string) => call<ProductMore>('GET', at(id, `/products/${e(pid)}/more`)),
  setMore: (id: string, pid: string, b: Partial<Pick<ProductMore, 'choices' | 'hours' | 'from' | 'pieces' | 'only'>>) => call<ProductMore>('PUT', at(id, `/products/${e(pid)}/more`), b),
  sizes: (id: string, pid: string, variants: Partial<Size>[]) => call<Item>('PUT', at(id, `/products/${e(pid)}/variants`), { variants }),
  stock: (id: string, low: boolean, q: string, cursor?: string | null) => call<{ items: StockRow[]; next: string | null }>('GET', at(id, `/stock${ask({ low: low ? '1' : null, q: q.trim(), cursor })}`)),
  inStock: (id: string, pid: string, b: { on: boolean; qty?: number; key: string }) => call<Item>('PUT', at(id, `/products/${e(pid)}/in-stock`), b),      // shopQuickStock (OFF)
  setStock: (id: string, b: { productId: string; variantId: string | null; kind: string; qty: number; key: string; note?: string; lowAt?: number | null }) => call<StockRow>('POST', at(id, '/stock'), b),
  stockLines: (id: string, pid: string) => call<StockMove[]>('GET', at(id, `/stock/${e(pid)}`)),
  orders: (id: string, state: string, q: string, cursor?: string | null) => call<{ items: StoreOrder[]; counts: Record<string, number>; next: string | null }>('GET', at(id, `/orders${ask({ state, q: q.trim(), cursor })}`)),
  order: (id: string, part: string) => call<StoreOrder>('GET', at(id, `/orders/${e(part)}`)),
  step: (id: string, part: string, step: string, b: { why?: string; code?: string; media?: string[]; key: string }) => call<StoreOrder>('POST', at(id, `/orders/${e(part)}/${step}`), b),
  handCode: (id: string, part: string) => call<Pick<StoreOrder, 'handCode' | 'handStuck' | 'times' | 'needs'>>('POST', at(id, `/hand-code/${e(part)}`)),
  supply: (id: string) => call<{ suppliers: Supplier[]; orders: SupplyOrder[] }>('GET', at(id, '/supply')),
  setSuppliers: (id: string, items: Supplier[]) => call<{ suppliers: Supplier[] }>('PUT', at(id, '/suppliers'), { items }),
  supplyOrder: (id: string, b: { supplier: string; lines: { sku: string; qty: number; cost?: number | null }[]; key: string }) => call<SupplyOrder>('POST', at(id, '/supply-orders'), b),
  supplyReceive: (id: string, po: string, b: { lines: { sku: string; qty: number }[]; key: string }) => call<SupplyOrder>('POST', at(id, `/supply-orders/${e(po)}/receive`), b),
  supplyCancel: (id: string, po: string) => call<SupplyOrder>('POST', at(id, `/supply-orders/${e(po)}/cancel`)),
  returnPickup: (id: string, part: string, problem: string, b: { how: 'buyer_brings' | 'store_collects' | 'courier' }) => call<ComesBack>('POST', at(id, `/orders/${e(part)}/problem/${e(problem)}/pickup`), b),
  returnCame: (id: string, part: string, problem: string, b: { fine: boolean; key: string }) => call<ComesBack>('POST', at(id, `/orders/${e(part)}/problem/${e(problem)}/received`), b),
  answerCancel: (id: string, part: string, b: { yes: boolean; why: string }) => call<StoreOrder>('POST', at(id, `/cancel-ask/${e(part)}`), b),      // shopCancelAsk (OFF)
  answer: (id: string, part: string, problem: string, b: { text: string; agree: boolean }) => call<StoreOrder>('POST', at(id, `/orders/${e(part)}/problem/${e(problem)}/answer`), b),
  sortPhotos: (id: string, urls: string[]) => call<{ groups: string[][] }>('POST', at(id, '/photos/sort'), { urls }, 60000),
  look: (id: string, b: { url: string; back: string; bright: boolean }) => call<{ url: string }>('POST', at(id, '/photos/look'), b, 60000),
  read: (id: string, text: string) => call<Partial<Item> & { missing: string[] }>('POST', at(id, '/products/read'), { text }),
  readList: (id: string, name: string, data: string) => call<{ rows: ListRow[]; more: boolean }>('POST', at(id, '/list/read'), { name, data }, 60000),
  names: (id: string, words: string, kind: string) => call<{ ideas: { name: string; taken: boolean }[] }>('GET', at(id, `/names${ask({ words, kind })}`)),
  kitchen: (id: string) => call<Cooking>('GET', at(id, '/kitchen')),
  cook: (id: string, b: { partId: string; do: 'start' | 'ready' | 'undo'; minutes?: number }) => call<Cooking>('POST', at(id, '/kitchen'), b),
  busy: (id: string, minutes: number) => call<Cooking>('PUT', at(id, '/kitchen/busy'), { minutes }),
  finished: (id: string, b: { productId: string; finished: boolean; qty?: number; key: string }) => call<Cooking>('PUT', at(id, '/kitchen/finished'), b),
  money: (id: string, cursor?: number | null) => call<{ coming: number; ready: number; next: number | null; items: MoneyRow[] }>('GET', at(id, `/money${cursor ? `?cursor=${cursor}` : ''}`)),
  cash: (id: string, day: string) => call<{ lines: CashLine[] } & Record<string, any>>('GET', at(id, `/cash?day=${day}`)),
  addCash: (id: string, b: { kind: string; amount: number; who: string; note: string; key: string }) => call<CashLine>('POST', at(id, '/cash'), b),
  feePapers: (id: string) => call<{ items: FeeMonth[] }>('GET', at(id, '/fee-papers')),
  reportPath: (id: string, name: string, day: string, kind: string, format: string, to?: string) => at(id, `/reports/${name}${ask({ day, kind, format, to })}`),
  offers: (id: string) => call<{ items: StoreOffer[] }>('GET', at(id, '/offers')),
  addOffer: (id: string, b: Record<string, unknown>) => call<StoreOffer>('POST', at(id, '/offers'), b),
  stopOffer: (id: string, oid: string) => call<StoreOffer>('POST', at(id, `/offers/${e(oid)}/stop`), {}),
  readPaper: (id: string, what: string, file: string) => call<PaperRead>('POST', at(id, '/papers/read'), { what, file }, 60000),
  lookPaper: (id: string, paper: string) => call<{ paper: string; says: string[] }>('PUT', at(id, `/papers/${e(paper)}/read`), {}, 60000),
  papers: (id: string) => call<StorePapersJson>('GET', at(id, '/papers')),
  readSlip: (id: string, b: { url?: string; text?: string }) => call<{ numbers: { number: string; kind: string; follows: boolean | null }[]; say: string }>('POST', at(id, '/slip/read'), b, 60000),
  alerts: (id: string) => call<StoreAlerts>('GET', at(id, '/alerts')),
  setAlerts: (id: string, b: Record<string, unknown>) => call<StoreAlerts>('PUT', at(id, '/alerts'), b),
  plans: (side: string, storeId: string) => call<{ items: PlanOffer[]; now: PlanUse | null; wallet: number; mayOpen: string | null }>('GET', `/shop/plans${ask({ side, storeId })}`),
  takePlan: (pid: string, b: { key: string; storeId: string | null; pay: 'online' | 'wallet'; total: number | null }) => call<{ use: PlanUse; payUrl: string | null; orderId?: string; testMode?: boolean }>('POST', `/shop/plans/${e(pid)}/take`, b),
  level: (id: string) => call<{ level: string | null; until: number | null; gives: string[]; bannerDays: number; bannerDaysLeft: number; newDaysAt: number | null }>('GET', at(id, '/level')),
  wallet: (side: string) => call<{ left: number; closed: boolean; canAdd: boolean; smallest: number | null; needed: boolean; lines: { id: string; what: string; why: string; amount: number; at: number }[] }>('GET', `/shop/wallet?side=${e(side)}`),
  addToWallet: (b: { side: string; amount: number; key: string }) => call<{ payUrl: string; orderId: string; testMode: boolean }>('POST', '/shop/wallet/add', b),
  leaveWallet: (side: string) => call<{ goesBack: number }>('POST', '/shop/wallet/leave', { side }),
  oneList: (id: string) => call<{ items: OneOrder[]; today: { source: string; name: string; orders: number; total: number }[] }>('GET', at(id, '/one-list')),
  ownStep: (jid: string, step: string) => call('POST', `/own-jobs/${e(jid)}/${step}`, {}, 30000),
  grow: (id: string) => call<{ videos: number; seen: number; best: number | null; postAt: string | null; least: number }>('GET', at(id, '/grow')),
  ownAsk: (b: { text?: string; url?: string }) => call<HelpAnswer>('POST', b.url ? '/own-apps/ask/voice' : '/own-apps/ask', b, 60000),
  liftAsk: (b: { text?: string; url?: string; side: 'person' | 'driver'; at: { lat: number; lng: number; name: string } | null }) => call<HelpAnswer>('POST', b.url ? '/lift/raji/voice' : '/lift/raji/ask', b, 60000),
  help: () => call<{ order: { id: string; number: string; say: string } | null; tickets: number; stores: { id: string; name: string }[]; driver: boolean; raji: boolean; voice: boolean }>('GET', '/shop/help'),
  ask: (b: { text?: string; url?: string; side: string; storeId?: string; partId?: string; productId?: string }) => call<HelpAnswer>('POST', b.url ? '/shop/help/voice' : '/shop/help/ask', b, 60000),
  seen: (id: string) => call<any>('GET', at(id)),
};
