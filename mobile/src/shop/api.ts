// The shop, the buyer's side: every address of the server in one place (backend: shop base, vibeloop4; own choices: shop_me.py).
import { create } from 'zustand';
import { call } from '../lib/api';
import { useConfig, useSwitch } from '../lib/config';
import { nameOf, namesFrom, type OneTapOrder } from '../lib/onetapRules';
import { findQuery, nearQuery, type Find, type FoodAsk } from './rules';
import type { Address, AddressReach, Bill, BrandCard, BrandChoice, Brands, Cart, Found, Home, Kind, LiveNow, Mine, Offer, Order, Part, Pay, PayWay, Points, Product, ProductFull, Repeat, Review, Reviews, Store } from './types';

const e = encodeURIComponent;
export const shop = {
  home: () => call<Home>('GET', '/shop/home'),
  kinds: () => call<Kind[]>('GET', '/shop/kinds'),
  find: (f: Find, cursor?: string | null) => call<Found>('GET', `/shop/search?${findQuery(f, cursor)}`),
  near: (at: { lat: number; lng: number } | null, km: number, ask: FoodAsk | null = null) => call<{ items: Store[]; map?: { url: string; credit?: string } | null }>('GET', `/shop/near?km=${km}${at ? `&lat=${at.lat}&lng=${at.lng}` : ''}${nearQuery(ask)}`),
  cuisines: () => call<{ items: { id: string; name: string }[] }>('GET', '/shop/cuisines'),      // shopFoodFind (OFF)
  product: (id: string) => call<ProductFull>('GET', `/shop/products/${e(id)}`),
  reviews: (id: string, cursor?: string | null) => call<Reviews>('GET', `/shop/products/${e(id)}/reviews${cursor ? `?cursor=${e(cursor)}` : ''}`),
  review: (id: string, b: Pick<Review, 'stars' | 'kind' | 'text' | 'media' | 'gifted'>) => call('POST', `/shop/products/${e(id)}/reviews`, b),
  others: (id: string) => call<Product[]>('GET', `/shop/products/${e(id)}/others`),
  like: (id: string) => call<Product[]>('GET', `/shop/products/${e(id)}/like`),
  tell: (id: string, variantId: string | null, on: boolean) => call(on ? 'PUT' : 'DELETE', `/shop/products/${e(id)}/tell${variantId ? `?variant=${e(variantId)}` : ''}`),
  prices: (id: string) => call<{ at: number; price: number }[]>('GET', `/shop/products/${e(id)}/prices`),
  open: (id: string) => call<{ url: string; host: string }>('POST', `/shop/products/${e(id)}/open`, {}),
  bought: (productId: string) => call<Order>('POST', '/shop/orders/outside', { productId }),
  report: (id: string, b: { why: string; text: string }) => call('POST', `/shop/products/${e(id)}/report`, b),
  compare: (ids: string[]) => call<{ items: Product[]; rows: { name: string; values: (string | null)[] }[] }>('GET', `/shop/compare?ids=${ids.map(e).join(',')}`),
  cart: (pay?: string) => call<Cart>('GET', pay ? `/shop/cart?pay=${e(pay)}` : '/shop/cart'),      // pay: a fee may depend on the way of paying (feeMore, OFF)
  /** gap part 11 (priceHistory OFF): lowest/highest of the real prices in 90 days and my alert */
  alertOf: (id: string) => call<{ now: number; low: number; high: number; days: number; alert: number | null; alertOn: boolean }>('GET', `/shop/products/${id}/alert`),
  priceAlert: (id: string, below: number | null) => below === null ? call<{ ok: boolean }>('DELETE', `/shop/products/${id}/alert`) : call<{ ok: boolean }>('PUT', `/shop/products/${id}/alert`, { below }),
  line: (productId: string, variantId: string | null, qty: number, picks?: string[], cake?: { write: string; eggless: boolean; day?: string }) => call<Cart>('PUT', '/shop/cart/lines', { productId, variantId, qty, ...(picks ? { picks } : {}), ...(cake ? { cake } : {}) }),
  setCart: (b: { addressId?: string; callOnArrival?: boolean; ways?: Record<string, string>; offer?: string | null; usePoints?: boolean }) => call<Cart>('PUT', '/shop/cart', b),
  payWays: () => call<PayWay[]>('GET', '/shop/pay-ways'),
  checkout: (payWay: string) => call<{ key: string; until: number; cart: Cart }>('POST', '/shop/checkout', { payWay }),
  place: (b: { payWay: string; key: string; mark: string; noReturnOk: boolean; laterAt?: number; ifMissing?: 'similar' | 'call' | 'remove'; /** shopInHush: the store's 1:1 chat it was placed from */ fromChat?: string }) => call<Order & { pay?: Pay | null }>('POST', '/shop/orders', { ...b, cancelOk: true /* the cart shows the rules for cancelling */ }, 30000),
  cartAt: (later: number, pay?: string) => call<Cart>('GET', `/shop/cart?later=${later}${pay ? `&pay=${e(pay)}` : ''}`),      // the hours, slots and price of the time it is for
  slots: (sid: string, way = '') => call<{ slots: { from: number; to: number; left?: number | null }[]; ifMissing: ('similar' | 'call' | 'remove')[] }>('GET', `/shop/stores/${encodeURIComponent(sid)}/slots${way ? `?way=${way}` : ''}`),
  addresses: () => call<Address[]>('GET', '/shop/addresses'),
  addAddress: (b: Omit<Address, 'id'>) => call<Address>('POST', '/shop/addresses', b),
  reach: () => call<{ items: AddressReach[] }>('GET', '/shop/addresses/reach'),      // shopAddressReach (OFF)
  quick: () => call<{ ready: boolean; payWay: string | null }>('GET', '/shop/quick'),
  groupOut: () => call<Cart>('DELETE', '/shop/cart/group'),
  dropAddress: (id: string) => call('DELETE', `/shop/addresses/${e(id)}`),
  orders: (show: string, q: string, cursor?: string | null) => call<{ items: Order[]; next: string | null }>('GET', `/shop/orders?show=${e(show)}${q.trim() ? `&q=${e(q.trim())}` : ''}${cursor ? `&cursor=${e(cursor)}` : ''}`),
  order: (id: string) => call<Order>('GET', `/shop/orders/${e(id)}`),
  cancel: (id: string, part: string) => call<Order>('POST', `/shop/orders/${e(id)}/parts/${e(part)}/cancel`, {}),
  askCancel: (id: string, part: string, why: string) => call<Order>('POST', `/shop/orders/${e(id)}/parts/${e(part)}/cancel-ask`, { why }),      // shopCancelAsk (OFF)
  problem: (id: string, part: string, b: { what: string; text: string; media: string[]; want: 'money' | 'new'; lineId?: string }) => call<Order>('POST', `/shop/orders/${e(id)}/parts/${e(part)}/problem`, b),
  toStaff: (id: string, part: string) => call<Order>('POST', `/shop/orders/${e(id)}/parts/${e(part)}/problem/staff`, {}),
  bill: (id: string) => call<Bill>('GET', `/shop/orders/${e(id)}/bill`),
  offers: () => call<Offer[]>('GET', '/shop/offers'),
  points: () => call<Points>('GET', '/shop/points'),
  pointStores: () => call<{ points: number; worth: number; stores: { id: string; name: string }[] }>('GET', '/shop/points/stores'),      // loyalty (shopLoyalty, OFF): 404 while off
  spendPoints: (storeId: string, points: number) => call<{ code: string; amount: number; until: number; points: number }>('POST', '/shop/points/spend', { storeId, points }),
  wishes: () => call<Product[]>('GET', '/shop/wishes'),
  wish: (id: string, on: boolean) => call(on ? 'PUT' : 'DELETE', `/shop/wishes/${e(id)}`),
  myShops: () => call<Store[]>('GET', '/shop/my-shops'),
  chat: (store: string, about?: string) => call<{ convId: string }>('POST', `/shop/stores/${e(store)}/chat`, { about: about ?? null }),
  repeats: () => call<Repeat[]>('GET', '/shop/repeats'),
  addRepeat: (b: { lines: { productId: string; variantId: string | null; qty: number }[]; every: 'day' | 'week'; days: number[]; minute: number; addressId: string; service: string }) => call<Repeat>('POST', '/shop/repeats', b),
  setRepeat: (id: string, state: 'on' | 'paused', pricesOk = false) => call<Repeat>('PATCH', `/shop/repeats/${e(id)}`, { state, pricesOk }),
  dropRepeat: (id: string) => call('DELETE', `/shop/repeats/${e(id)}`),
  live: (at: { lat: number; lng: number } | null, km: number) => call<LiveNow>('GET', `/shop/live?km=${km}${at ? `&lat=${at.lat}&lng=${at.lng}` : ''}`),
  ownOrders: () => Promise.all([call<{ items: OneTapOrder[] }>('GET', '/onetap/orders'), call<{ apps: { app: string; name: string }[] }>('GET', '/onetap/status')]).then(([o, s]) => { const names = namesFrom(s.apps); return o.items.map(x => ({ ...x, name: nameOf(x.app, names[x.app]) })); }),
  tellLive: (on: boolean) => call('POST', '/shop/live/tell', { on }),
  brands: (q: string, kind: string | null, cursor?: string | null) => call<Brands>('GET', `/shop/brands?q=${e(q.trim())}${kind ? `&kind=${e(kind)}` : ''}${cursor ? `&cursor=${e(cursor)}` : ''}`),
  brand: (id: string) => call<BrandCard>('GET', `/shop/brands/${e(id)}`),
  brandTap: (id: string) => call<{ url: string }>('POST', `/shop/brands/${e(id)}/tap`, {}),
  brandMe: () => call<BrandChoice>('GET', '/shop/brands/me'),
  setBrandMe: (b: { show?: boolean; pick?: boolean; hide?: string; unhide?: string }) => call<BrandChoice>('PUT', '/shop/brands/me', b),
  me: () => call<Mine>('GET', '/shop/me'),
  setMe: (b: { simple?: boolean; parts?: Partial<Record<Part, boolean>> }) => call<Mine>('PUT', '/shop/me', b),
};

/** What this person chose, the number on the cart and the products picked to compare: shared by the shop's pages, gone when the app closes. */
export const useShop = create<{ mine: Mine | null; cart: number; compare: string[]; /** shopGroupCart (OFF): the list of a chat that is being filled in its store */ group: { chat: string; store: string } | null; /** shopInHush (OFF): the store's own chat the buyer came from, so the order comes back to it */ chat: { conv: string; store: string } | null }>()(() => ({ mine: null, cart: 0, compare: [], group: null, chat: null }));
export const loadMine = () => shop.me().then(mine => useShop.setState({ mine })).catch(() => {});
export const SWITCH: Record<Part, string> = { cartRemind: 'shopCartRemind', near: 'shopNear', offers: 'shopOffers', rewards: 'shopRewards', wishes: 'shopWishes', compare: 'shopCompare', videos: 'shopVideos', raji: 'shopRaji', priceDrop: 'shopPriceDrop', back: 'shopBack', ask: 'shopReviewAsk', games: 'shopGames' };
/** A part is drawn only when admin has it on and the person didn't turn it off. */
export const usePart = (p: Part): boolean => { const on = useSwitch(SWITCH[p]); const mine = useShop(s => s.mine?.parts[p]?.on !== false); return on && mine; };
export const shopOn = () => (useConfig.getState().cfg.features as any)?.shop === true;
