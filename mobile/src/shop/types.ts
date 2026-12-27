// The shop, the buyer's side (features.shop, OFF): the answers of the server the buyer's screens read.
// Money is always whole paise. null = not set or not known: the screen says so, it never makes up a number.
import type { CancelRule } from './cancelRule';
export type Kind = { id: string; name: string; icon: string; count?: number; children?: { id: string; name: string }[] };
export type Way = 'quick' | 'standard' | 'online';      // quick: a driver or the shop itself, today; online: the other store's own page
export type Product = { id: string; name: string; picture: string | null; price: number | null; was: number | null; flash?: { price: number; until: number; left: number } | null; store: { id: string; stars?: { stars: number; count: number } | null; name: string; checked?: boolean; /** a store of our own */ ours?: boolean }; km: number | null;
  way: Way; reach: string | null; stock: number | null; stars: number | null; reviews: number; url?: string | null; kind?: string; wished?: boolean; section?: string | null; veg?: "veg" | "egg" | "nonveg" | null; /** false: the store is closed now, so it can be seen and not ordered */ storeOpen?: boolean; opensAt?: string | null; /** why it can't be ordered at this time: its hours, its first day */ wait?: string | null; /** this person is told when it is back */ tell?: boolean; /** hourMenu (OFF): the hours a dish is made in */ madeAt?: { from: string; to: string } };
export type Variant = { id: string; name: string; price: number | null; was: number | null; stock: number | null };
export type ReachWay = { id: string; name: string; note: string | null; fee: number | null; open: boolean; why?: string | null };
export type ProductFull = Product & { pictures: string[]; about: string; gst: boolean; variants: Variant[]; details: { name: string; value: string; note?: string }[]; ways: ReachWay[];
  returns: { allowed: boolean; days: number | null; text: string }; asks: { chat: boolean }; orderWays: OrderWay[]; combo?: { name: string; qty: number }[]; bulk?: { from: number; price: number }[]; choices?: { id: string; name: string; price: number }[]; /** shopDishTimes (OFF) */ makeMin?: number; hours?: string | null; pieces?: number | null; starts?: number | null };
export type Review = { id: string; name: string; stars: number; kind: 'full' | 'short' | 'hype' | 'idea'; text: string; at: number; media: { url: string; type: 'image' | 'video' }[]; gifted?: boolean; mine?: boolean; answer: { text: string; at: number } | null };
export type Reviews = { stars: number | null; count: number; by: Record<'1' | '2' | '3' | '4' | '5', number>; items: Review[]; next: string | null; canWrite: boolean; /** what this person wrote before: writing again changes it */ own: Review | null };
export type Store = { id: string; name: string; open: boolean; until: string | null; km: number | null; lat: number | null; lng: number | null; checked?: boolean; kind?: string; /** shopFoodFind (OFF) */ cuisines?: string[]; collect?: { open: boolean; why: string | null } };
export type Line = { id: string; productId: string; variantId: string | null; name: string; variant: string | null; picture: string | null; qty: number; price: number; was: number | null; problem: string | null; max: number | null; /** shopGroupCart (OFF): from the list of a chat */ group?: boolean };
export type Cost = { key: string; name: string; amount: number; /** it doesn't come back when the person cancels (feeMore, OFF) */ stays?: boolean };                       // products, offers (minus), gst, packing, delivery, fee …
export type CartPart = { /** shopStreetFee (OFF): the street run this home is in */ street?: { phase: 'gather' | 'order'; homes: number; at: number; saved: number } | null; /** cancelRules (OFF): the rule for cancelling, now and when it is ordered for later */ cancel?: CancelRule | null; cancelLater?: CancelRule | null; /** shopAddressReach (OFF): does this store deliver to the chosen address */ reach?: Reach | null; store: { id: string; name: string }; lines: Line[]; ways: ReachWay[]; way: string | null; /** the store lets a buyer cancel also after its yes */ cancelAfterYes?: boolean; noReturn: string[]; /** shopDishTimes (OFF): minutes to make it */ makeMin?: number; /** shopBigOrders (OFF): so many pieces need notice; ready = the first time it can be there */ big?: { from: number; hours: number; ready: number };
  /** Outside the shop's order limits, and what is missing */ limit?: { why: 'least' | 'most' | 'far'; amount?: number; more?: number; metres?: number } | null; /** Buy so much more and the delivery costs less, or nothing */ next?: { more: number; fee: number } | null };
export type Cart = { /** shopGroupCart (OFF): the list of a chat that is in this cart */ group?: { chat: string; store: string }; parts: CartPart[]; costs: Cost[]; total: number; mark: string; gstIncluded: boolean; gst?: { before: number; tax: number } | null; count: number; address: Address | null; callOnArrival: boolean; offer: string | null; /** shopCodeWhy (OFF): why the typed code takes nothing off */ offerWhy?: string; /** shopSlotPlan (OFF): the next free time when the chosen one is full */ nextSlot?: { store: string; way: string; from: number; to: number } | null; points: { have: number; worth: number; use: boolean } | null };
export type Address = { id: string; label: string; name: string; phone: string; text: string; pin: string; lat?: number | null; lng?: number | null };
export type PayWay = { id: string; name: string; note: string | null; open: boolean; why: string | null };
export type OrderWay = 'loopvib' | 'outside' | 'store';      // LoopVib takes the order · the store's own page · straight to the store, in its chat
export type PartState = 'placed' | 'accepted' | 'packed' | 'picked_up' | 'delivered' | 'refused' | 'cancelled' | 'came_back';
export type ProblemState = 'open' | 'agreed' | 'refused' | 'staff' | 'done' | string;
export type OrderPart = { id: string; store: { id: string; name: string; /** warmClock (OFF): a store that cooks */ food?: boolean; chat?: string | null; lat?: number | null; lng?: number | null }; state: PartState; reach: string | null; lines: { productId: string; name: string; variant: string | null; picture: string | null; qty: number; price: number; id: string; variantId?: string | null; canReview: boolean }[]; service: string;
  steps: { state: PartState; at: number; why?: string }[]; answerBy?: number | null; photos?: { step: string; url: string; at: number }[]; total: number; collect: { code: string; until: number | null } | null; driver: { name: string; minutes: number | null } | null; doorCode: string | null; times?: Times | null; /** shopCookSteps (OFF) */ making?: { from: number; ready: number | null }; needs?: Needs; canCancel: boolean; /** what goes back and what stays if I cancel now, in paise */ cancel?: (CancelRule & { paid: boolean; back: number; stays: number; freeUntil: number | null }) | null; canReport: boolean; hasBill: boolean; problem: { id: string; what: string; state: ProblemState; answer: string | null; at: number; want?: string; byStaff?: boolean; back?: { amount: number; byHand: boolean } | null } | null; /** shopRefundSteps (OFF): each money back as it stands */ refunds?: RefundStep[]; /** shopCancelAsk (OFF) */ cancelAsk?: CancelAsk | null; canAskCancel?: boolean };
export type Order = { id: string; number: string; at: number; way: OrderWay; payState: string; /** the payment that waits, while it waits */ payOrderId?: string | null; parts: OrderPart[]; costs: Cost[]; total: number; payWay: string; address: Address | null; url?: string | null; laterAt?: number | null; convId?: string | null };
/** One bill of an order: the store's own, LoopVib's for its fee, or a credit note. */
export type Paper = { number: string; title: string; soldBy: string; gstin: string | null; at: number; lines: { name: string; qty: number; full: number; off: number; amount: number }[]; /** shopTwoOffers (OFF): two offers on one bill, each with who gives it */ offers?: { name: string; off: number; who: string }[]; total: number; tax: number; words: string; credit: boolean; test: boolean };
export type Bill = { order: string; payWay: string; papers: Paper[]; pdf: string };
export type Pay = { payUrl?: string | null; orderId?: string; testMode?: boolean };
export type Offer = { id: string; code: string | null; name: string; text: string; until: number | null; store: { id: string; name: string } | null; arrive?: boolean; lat?: number | null; lng?: number | null };
export type Points = { points: number; worth: number | null; endsAt: number | null; lines: { id: string; name: string; points: number; at: number }[] };
export type Home = { address: Address | null; kinds: Kind[]; near: Product[]; picks: Product[]; chosen?: Product[]; offers: Offer[]; counts: { cart: number; coming: number; shops: number } };
export type Found = { items: Product[]; total: number; shops: number; next: string | null };
export type Repeat = { id: string; lines: { productId: string; variantId: string | null; name: string; qty: number }[]; every: 'day' | 'week'; days: number[]; minute: number; addressId: string | null; service: string; nextAt: number | null; state: 'on' | 'paused' | 'ended' };
export const PARTS = ['cartRemind', 'near', 'offers', 'rewards', 'wishes', 'compare', 'videos', 'raji', 'priceDrop', 'back', 'ask', 'games'] as const;
export type Part = (typeof PARTS)[number];
export type Mine = { simple: boolean; parts: Record<Part, { allowed: boolean; on: boolean }> };
// Other brands: a link and a promotion, nothing else.
export type BrandCard = { id: string; name: string; what: string; picture: string | null; label: 'partner' | 'sponsored'; host: string; about?: string; pictures?: string[]; until?: number | null };
export type Brands = { kinds: { id: string; name: string }[]; items: BrandCard[]; next: string | null };
export type BrandChoice = { show: boolean; pick: boolean; hidden: { id: string; name: string }[] };
// The live map before ordering. Drivers are rough spots without a name; null = not known yet.
export type Span = { from: number; to: number; unit?: 'minute' | 'day' };
export type LiveNow = { map: { url: string; credit?: string } | null; stores: (Store & { minutes?: Span | null })[]; drivers: { lat: number; lng: number; vehicle: string }[]; free: number | null; times: { id: string; name: string; from: number | null; to: number | null; unit: 'minute' | 'day' }[]; again: number; /** this person is told once when Quick is ready here; not there = no button */ tell?: boolean };
/** When it is ready, picked up and there (server shop_order_times.py): about is a guess, at is when it happened, late in minutes. null: not known. */
export type Moment = { about: number | null; at: number | null; late: number };
export type Times = { ready: Moment; picked: Moment; arrive: Moment };
/** Whether a code is asked. Never the code. */
export type Needs = { handover: boolean; door: boolean; collect: boolean };

/** One money back of a part (shop_pay.refund_steps). A day the server doesn't know is null. */
export type RefundStep = { amount: number; asked: number | null; byHand: boolean; sent: number | null; done: number | null; stopped: boolean; stoppedAt: number | null };
/** The buyer asked the store to cancel (shop_orders.ask_cancel); the store says yes or no. */
export type CancelAsk = { state: 'asked' | 'yes' | 'no'; at: number; why: string; answer: string | null; answeredAt: number | null };
export type Reach = 'yes' | 'far' | 'collect';
/** shopAddressReach: per saved address, the stores of the cart and whether each delivers there (null: not about the address). */
export type AddressReach = { id: string; stores: { id: string; name: string; reach: Reach | null }[] };
