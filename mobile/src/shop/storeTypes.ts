// The shop, the store's own side (features.shop, OFF): what the server answers (.coord/SHOP_API.md section 6; tools: shop_store_tools.py; money: shop_pay.py).
// Money is whole paise. null = not set or not known: the screen says so.
import type { Needs, Times } from './types';
export type Hours = Partial<Record<Day, [string, string][]>>;
export const DAYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'] as const;
export type Day = (typeof DAYS)[number];
export type Service = 'quick' | 'standard' | 'courier' | 'collect';
export type OrderWay = 'loopvib' | 'outside' | 'store';
export type StoreState = 'draft' | 'waiting' | 'open' | 'refused' | 'paused' | 'blocked' | 'closed';
export type Role = 'owner' | 'manager' | 'products' | 'orders' | 'accounts' | 'help' | 'stock';
export type Holiday = { from: string; to: string; name: string };
export type MyStore = { id: string; name: string; kind: string; about: string; logo: string | null; banner: string | null; state: StoreState; reason: string | null; open: boolean; until: string | null; pausedUntil: number | null;
  address: string; pin: string; town: string; district?: string; stateCode?: string; lat: number | null; lng: number | null; hours: Hours; services: Service[]; orderWays: OrderWay[]; siteUrl: string | null; appUrl: string | null; selfDelivery: boolean; quickKm: number | null;
  parentId: string | null; settings: { days?: number; holidays?: Holiday[]; busyMin?: number; quickPins?: string[]; quickHours?: string[]; streetRun?: boolean } & Record<string, unknown>; role: Role };
export type StoreKind = { id: string; name: string; note: string; icon: string; papers: string[]; ifHave: string[]; asks: Step[]; services: Service[]; kinds: string[] };
export type Step = 'place' | 'hours' | 'ways' | 'site';
export type Today = { role: Role; booking?: { today: number; people: number; ask: number; next: { id: string; at: number; people: number; what: string } | null; free: number | null }; new?: number; toPack?: number; ready?: number; onTheWay?: number; cameBack?: number; problems?: number; orders?: number; sold?: number; low?: { productId: string; variantId: string | null; name: string; left: number }[];
  products?: Record<string, number>; tools: string[];
  /** shopStoreStars, shopHomeBookings (OFF) */ stars?: { stars: number; count: number }; bookings?: { asked: number; today: number; next: { id: string; what: string; at: number; people: number } | null } };
export type Ask = { name: string; kind?: 'text' | 'number' | 'date' | 'choice'; must?: boolean; unit?: string; options?: string[] };
export type Size = { id?: string; name: string; options: Record<string, string>; price: number | null; was: number | null; sku: string; barcode: string; picture: string | null; active: boolean; stock: number | null };
export type ItemState = 'draft' | 'waiting' | 'live' | 'hidden' | 'refused' | 'blocked';
/** Beside price and stock: choices and hours of a dish, a special edition. menu, editions: is the part on here. ours: a store of our own. */
export type ProductMore = { section?: string | null; veg?: 'veg' | 'egg' | 'nonveg' | null; choices: { id: string; name: string; price: number }[]; hours: { from: string; to: string } | null; from: number | null; pieces: number | null; only: string[]; menu: boolean; editions: boolean; ours: boolean; /** shopDishTimes (OFF) */ makeMin?: number | null; times?: boolean };
export type Item = { id: string; storeId: string; state: ItemState; reason: string | null; name: string; about: string; price: number | null; was: number | null; kindId: string | null; pictures: string[]; videos: string[]; unit: string; brand: string; sku: string;
  barcode: string; hsn: string; grams: number | null; gstBps: number | null; gstIncluded: boolean; details: { name: string; value: string }[]; services: Service[] | null; orderWays: OrderWay[] | null; url: string | null; returnDays: number | null; noReturn: boolean;
  age18: boolean; mostPerOrder: number | null; offeredLater: boolean; combo: { productId: string; variantId?: string | null; qty: number }[]; bulk: { from: number; price: number }[]; stock: number | null; onHand: number | null; lowAt: number | null; sold: number; variants: Size[] };
export type StockRow = { productId: string; variantId: string | null; name: string; onHand: number; held: number; free: number; damaged: number; lowAt: number | null };
export type StockMove = { kind: string; qty: number; note: string; variantId: string | null; at: number };
/** LoopVib's own invoice to the store for one month (server shop_fee_papers.py) */
export type FeeMonth = { month: string; name: string; papers: { title: string; number: string | null; at: number; total: number; tax: number; credit: boolean }[] };
export type Coming = { name: string; vehicle: string | null; back: boolean; metres: number | null; minutes: number | null; live: { lat: number; lng: number; at: number } | null; map: { url: string; credit?: string } | null; store: { lat: number; lng: number } | null };
export type PartState = 'placed' | 'accepted' | 'packed' | 'picked_up' | 'delivered' | 'refused' | 'cancelled' | 'came_back';
export type Problem = { id: string; what: string; text: string; media: string[]; want: string; state: string; answer: string | null; lineId: string | null; at: number; byStaff?: boolean; back?: { amount: number; byHand: boolean } | null; comesBack?: ComesBack | null };
export type ComesBack = { how: 'buyer_brings' | 'store_collects' | 'courier' | null; when: number | null; at: number; came: number | null; fine?: boolean; note?: string };
export type Supplier = { id?: string; name: string; phone: string; note: string };
export type SupplyOrder = { id: string; supplier: string; state: 'open' | 'received' | 'cancelled'; at: number; lines: { sku: string; qty: number; cost: number | null; came: number }[] };
export type PriceLine = { productId: string; variantId: string; name: string; old: number; new: number };
/** shopPriceMany (OFF): what a change of all prices would do, or did. */
export type PricePlan = { done: boolean; n: number; seen?: string; items?: PriceLine[]; stay?: PriceLine[]; stays?: number };
export type Prices = { days: number; items: { id: string; name: string; picture: string | null; price: number; was: number | null; low: number; changes: { at: number; price: number }[] }[]; undo: { at: number; percent: number; n: number } | null };
export type StoreOrder = { /** shopStreetFee (OFF): orders of one trip carry the same letters */ street?: { run: string; orders: number } | null; /** shopCancelAsk (OFF) */ cancelAsk?: import('./types').CancelAsk | null; id: string; orderId: string; number: string; at: number; way: OrderWay; payWay: string; payState: string; state: PartState; stateAt: number; service: Service; answerBy: number | null; laterAt: number | null; total: number;
  buyer: { id: string; name: string } | null; town: string | null; lines: { id: string; productId: string; name: string; variant: string | null; picture: string | null; qty: number; price: number }[]; next: PartState[]; collectCash: number | null; cashBy?: 'store' | 'driver';
  address?: { name: string; text: string; pin: string; phone: string | null; lat: number | null; lng: number | null } | null; callOnArrival?: boolean; driver?: Coming | null; steps?: { state: PartState; at: number; why?: string | null }[]; photos?: { step: string; url: string; at: number }[]; problems?: Problem[]; times?: Times | null; needs?: Needs; handCode?: string | null; handStuck?: boolean };
export type Person = { id: string; name: string; handle: string; role: Role; at: number };
export type Cooking = { items: { partId: string; number: string; at: number; laterAt: number | null; service: Service; lines: { name: string; variant: string | null; qty: number }[]; from: number | null; minutes: number | null; ready: number | null; /** shopDishTimes (OFF): the minutes the store gave its dishes */ make?: number | null; /** shopCookFirst (OFF) */ first?: boolean }[];
  busyMin: number; menu: { productId: string; name: string; finished: boolean }[]; canFirst?: boolean; /** shopDishTimes, shopBigOrders (OFF): the store's own numbers */ limits?: KitchenLimits & { times: boolean; big: boolean; making: number } | null };
export type KitchenLimits = { most: number | null; bigFrom: number | null; bigHours: number | null };
export type ListRow = Partial<Pick<Item, 'name' | 'price' | 'was' | 'unit' | 'brand' | 'barcode' | 'sku' | 'hsn' | 'about' | 'gstBps'>> & { stock?: number; bad: string[] };
export type MoneyRow = { id: string; order: string; partId: string; state: 'waiting' | 'ready' | 'paid' | 'held'; at: number; ref: string | null; gstByUs?: number | null; left: number; sold: number | null; packing: number | null; delivery: number | null; fee: number | null; feeTax: number | null; tcs: number | null; tds: number | null; storePays?: number; tookCash: number | null; toStore: number | null; sent: number | null };
export type CashLine = { id: string; kind: string; amount: number; who: string; note: string; at: number };
/** An offer of LoopVib that this store gives a part of, only after its yes. */
export type SharedOffer = { id: string; name: string; text: string; code: string | null; from: number; until: number | null; rule: { amount?: number; bps?: number; most?: number; leastOrder?: number }; storeBps: number; yes: boolean | null };
export type StoreOffer = { id: string; code: string | null; name: string; text: string; rule: Record<string, unknown>; from: number; until: number | null; mostUses: number | null; used: number; state: string };
/** A plan of LoopVib for a store or a driver. `notSet` names what the admin has not priced. */
export type PlanCost = { lines: { kind: string; gross: number; tax: number; notSet?: boolean }[]; total: number; tax: number; notSet: string[]; backIfNo: number };
export type PlanOffer = { id: string; name: string; days: number; price: number | null; what: { lines?: string[]; level?: string; bannerDays?: number }; trialDays: number; cost: PlanCost; limits?: PlanLimit[] };
/** What a plan carries (switch shopPlanLimits). used and newAt only for the plan that runs. */
export type PlanLimit = { what: string; most: number; used?: number; newAt?: number | null };
export type PlanUse = { id: string; planId: string; name: string; state: string; from: number; until: number; storeId: string | null };
/** How a new order rings: for the store, and for each person who works with the orders. */
export type StoreAlerts = { on: boolean; from: string | null; to: string | null; mayChange: boolean; seconds: number; people: { id: string; name: string; me: boolean; on: boolean }[] };
