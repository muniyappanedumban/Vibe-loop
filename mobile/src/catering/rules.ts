// Food, Catering & Events (owner 28 Dec, the last item): the words and small rules of the app screens. Pure, no React.
// Server: backend/app/catering*.py by vibeloop5 (switch `catering` under shop + shopBookings; parts cateringQuotes/Staff/Travel/Fees/Plans/Pdfs, all OFF).
// Caterers and event planners share every screen; `kind` tells them apart: a planner shows an items catalogue where a caterer shows menus.
// Every amount comes from the server in paise and is shown as it came; the app never adds, multiplies or guesses money.

import { clockTime } from '../lib/locale';

export type Kind = 'catering' | 'event_plan';
export type Veg = 'veg' | 'nonveg' | 'mixed';
export type Named = { id: string; name: string };
export type Start = { on: boolean; parts: { quotes: boolean; staff: boolean; travel: boolean; fees: boolean; plans: boolean; pdfs: boolean }; kinds?: Named[]; events: Named[]; cuisines: string[]; styles: Named[]; diets: Named[]; services: Named[]; mine: string[]; saved: string[]; map?: { url: string; credit?: string; name?: string } | null };
export type Card = { id: string; kind?: Kind; lat?: number | null; lng?: number | null; name: string; logo: string | null; type: string; cuisines: string[]; events: string[]; styles: string[]; diets: string[]; guests: { least: number; most: number }; perGuestFrom: number | null; minValue: number | null; km: number | null; stars: number | null; done: number; free: boolean | null; travelKm: number | null; site?: string | null; loopvibSite?: string | null };
/** A guest-count band with its own veg / non-veg price a guest (null = the plain price stands). */
export type Slab = { from: number; to: number | null; veg?: number | null; nonveg?: number | null };
export type Menu = { id: string; name: string; kind: Veg; items: string[]; perGuest: { veg?: number | null; nonveg?: number | null }; slabs: Slab[]; includes?: string[]; about?: string };
export type Item = { id: string; name: string; group: string; amount: number; per: 'event' | 'unit' | 'hour' | 'guest'; veg?: boolean };
export type Team = { role: string; name: string; photo: string | null; experience: string; languages: string[]; skills: string[]; areas?: string[]; phone?: string | null };
export type Picture = { kind: string; url: string; caption?: string };
export type Provider = Card & { about: string; areas: string[]; services: string[]; menus: Menu[]; packages: Menu[]; items?: Item[]; team: Team[]; gallery: Picture[]; portfolio: { event: string; guests: number; day: number; photos: string[] }[];
  reviews: { count: number; stars: number | null; aspects: Record<string, number>; recent?: { stars: Record<string, number> | null; text: string; at: number; reply?: string | null }[] }; policy: { cancel: string; terms: string }; canChat: boolean; licences?: Licence[]; notice?: { text: string } | null };
/** A licence badge as the server shows it: only types the admin shows, only when checked right; never a file or a number. */
export type Licence = { paper: string; name: string; verified: boolean; ends: number | null; checkedAt: number | null };
/** One of the store's own papers (Trust vault): state missing | looking | again | ended | right; how = needed | optional. */
export type Paper = { paper: string; name: string; state: string; how: string; until?: number | null; why?: string | null };
/** The admin's lists (names only, never money), as GET /catering/stores/{sid} sends them. */
export type Kinds = { kinds: Record<string, string>; events: Record<string, string>; styles: Record<string, string>; diets: Record<string, string>; services: Record<string, string>; roles: Record<string, string>; galleryKinds: string[]; aspects: string[]; cuisines: string[]; types: string[]; slabs: [number, number | null][] };
export type Need = { event: string; day: string; from: string; until: string; lat?: number; lng?: number; pin?: string; guests: { veg: number; nonveg: number }; menuId?: string; packageId?: string; custom?: { name: string; veg: boolean }[];
  items?: { id: string; qty: number }[]; diet: string[]; style?: string; services: string[]; staff: { role: string; count: number; hours: number }[]; code?: string };
export type Line = { key: string; name: string; amount: number; basis: string; payer: 'customer' | 'provider'; to: 'provider' | 'loopvib'; tax?: number };
export type Price = { lines: Line[]; total: number; fees: number; owed?: number; perGuest: number; guests?: { veg: number; nonveg: number; billed: number }; advance: number; balance: number; km: number | null; estimated: boolean; free?: boolean; why?: string | null; eventName?: string; deadlines: Record<string, number | null>; staff: { suggested: { role: string; count: number }[]; chosen: { role: string; count: number; hours?: number }[] }; explain: string[] };
export type Quote = { v: number; at: number; by: string; price: Price; total: number; perGuest: number; note: string; state: string; until: number };
export type View = { id: string; storeId: string; kind?: Kind; store: { name: string; logo: string | null; phoneOk: boolean }; customer?: { name: string | null } | null; event: string; eventName?: string; day: string; from: number; until: number; guests: { veg: number; nonveg: number; billed?: number }; menu: string | null; style: string | null; services: string[] | null; staff: { role: string; count: number }[] | null; diet: string[] | null; code?: string | null; says?: string; note?: string;
  state: string; history: { state: string; at: number; by: string; why?: string }[]; price: Price | null; quotes: Quote[]; pay: { advance: number; balance: number; said: Partial<Record<'advance' | 'final', unknown>>; confirmed: Partial<Record<'advance' | 'final', unknown>>; outside: boolean }; deadlines: Record<string, number | null>; chatId: string | null; papers: { kind: string; no: string; at: number }[]; moves: string[]; canReview: boolean; review: Record<string, number> | null };
export type Compare = { bid: string; provider: { id: string; name: string; logo: string | null }; state: string; total: number | null; perGuest: number | null; fees?: number | null; menu: string | null; services: string[] | null; delivery: number; free: boolean; cancel: string | null; stars: number | null; quoteV?: number | null; until?: number | null };
/** What a provider saves (PUT /catering/stores/{sid}); every field may be missing on a fresh store. Money in paise, typed by the provider. */
export type Rate = { perHour?: number | null; minHours?: number | null; overtimeAfterH?: number | null; overtimeBps?: number | null; meals?: number | null };
export type Setup = { on?: boolean; type?: string | null; cuisines?: string[]; events?: string[]; styles?: string[]; diets?: string[]; services?: string[]; guests?: { least?: number | null; most?: number | null }; minValue?: number | null; aheadDays?: number | null; perDay?: number | null; travelKm?: number | null; areas?: string[]; urgentOk?: boolean | null;
  menus?: Menu[]; packages?: Menu[]; items?: Item[]; rates?: { veg?: number | null; nonveg?: number | null }; slabs?: Slab[]; gstOnTop?: boolean | null; staffRates?: Record<string, Rate>; travel?: { perKm?: number | null; fixed?: number | null; freeKm?: number | null; vehicle?: number | null; outstationPerDay?: number | null; stayPerNight?: number | null };
  prep?: Record<string, number>; blocked?: string[]; team?: Team[]; gallery?: Picture[]; policy?: { cancel?: string; terms?: string }; about?: string | null };
/** GET /catering/stores/{sid}: the set-up with the admin's lists, the store's state and its papers. */
export type SetupWrap = { setup: Setup; kinds: Kinds; parts: Record<string, boolean>; kind: Kind; state: string; reason: string | null; times?: Record<string, unknown>; papers: { papers: Paper[]; by: string; closed: boolean; ok: boolean }; shown: Record<string, boolean>; notice: { text: string } | null };
export type Desk = { enquiries: number; quotes: number; byState: Record<string, number>; next: string[]; owed: number; plan: { name: string; until: number } | null; reviews: { count: number; stars: number | null }; fees: { kind: string; name: string; state: string; paid: boolean }[] };

type Tr = (key: string, en: string) => string;
const K = 'app.catering.';

export const PROVIDER_TYPES = ['individual', 'company', 'event_caterer', 'restaurant', 'home_based', 'event_planner'] as const;
export const ITEM_GROUPS = ['beverages', 'live_counters', 'equipment', 'setup', 'cleanup', 'delivery', 'decoration', 'venue', 'stage', 'lighting', 'sound', 'photo', 'video', 'makeup', 'invitations', 'transport', 'priest', 'music', 'anchor', 'flowers', 'other'] as const;
export const ASPECTS = ['food', 'taste', 'quantity', 'hygiene', 'timeliness', 'staff', 'serving', 'setup', 'overall'] as const;
/** The 24 lines of a price, in the server's order, plus the planners' lines. */
export const LINE_KEYS = ['veg_food', 'nonveg_food', 'extra_items', 'beverages', 'live_counters', 'slab_adjust', 'extra_guests', 'serving_staff', 'chef_kitchen', 'supervisor', 'setup', 'cleanup', 'delivery', 'travel', 'vehicle', 'equipment', 'special', 'discount', 'booking_fee', 'fee_buyer', 'fee_store', 'commission', 'gst', 'advance', 'balance', 'refund',
  'decoration', 'venue', 'stage_sound', 'photo_video', 'makeup', 'transport', 'rituals', 'entertainment'] as const;

/** A planner shows what it brings (decoration, stage, photo…); a caterer shows menus and packages. */
export const showsItems = (kind: Kind | undefined | null): boolean => kind === 'event_plan';

export const kindWord = (k: Kind | string | undefined, t: Tr): string => (k === 'event_plan' ? t(K + 'kind_event', 'Event planner') : t(K + 'kind_cater', 'Caterer'));
export const typeWord = (x: string, t: Tr): string => ({ individual: t(K + 'ty_individual', 'One person'), company: t(K + 'ty_company', 'Company'), event_caterer: t(K + 'ty_event', 'Event caterer'), restaurant: t(K + 'ty_restaurant', 'Restaurant'), home_based: t(K + 'ty_home', 'Home kitchen'), event_planner: t(K + 'ty_planner', 'Event planner') } as Record<string, string>)[x] ?? x;
export const vegWord = (v: Veg, t: Tr): string => (v === 'veg' ? t(K + 'veg', 'Veg') : v === 'nonveg' ? t(K + 'nonveg', 'Non-veg') : t(K + 'mixed', 'Veg and non-veg'));
export const vegOf = (g: { veg: number; nonveg: number }): Veg => (g.nonveg <= 0 ? 'veg' : g.veg <= 0 ? 'nonveg' : 'mixed');
export const guestsOf = (g: { veg: number; nonveg: number }): number => Math.max(0, g.veg) + Math.max(0, g.nonveg);

/** The state of a booking in plain words, for the customer and the provider. */
export const stateWord = (s: string, t: Tr): string => ({
  asked: t(K + 'st_asked', 'Sent, waiting for the provider'), quoteNeed: t(K + 'st_quoteneed', 'Quote asked for'), quoteSent: t(K + 'st_quotesent', 'Quote received'), approval: t(K + 'st_approval', 'Your yes is needed'),
  pay: t(K + 'st_pay', 'Advance to pay'), paying: t(K + 'st_paying', 'Payment said, provider checks'), yes: t(K + 'st_yes', 'Confirmed'), prep: t(K + 'st_prep', 'Being prepared'), ready: t(K + 'st_ready', 'Ready'), going: t(K + 'st_going', 'Under way'),
  came: t(K + 'st_came', 'Completed'), cancelAsk: t(K + 'st_cancelask', 'Cancellation asked for'), cancelled: t(K + 'st_cancelled', 'Cancelled'), refundDue: t(K + 'st_refunddue', 'Refund on its way'), refunded: t(K + 'st_refunded', 'Refunded'),
  disputed: t(K + 'st_disputed', 'In dispute'), no: t(K + 'st_no', 'Declined by the provider'), missed: t(K + 'st_missed', 'Did not happen') } as Record<string, string>)[s] ?? s;
export const paperStateWord = (s: string, t: Tr): string => ({ missing: t(K + 'ps_missing', 'Not uploaded'), looking: t(K + 'ps_sent', 'Under review'), right: t(K + 'ps_checked', 'Checked'), again: t(K + 'ps_refused', 'Upload again'), ended: t(K + 'ps_expired', 'Expired') } as Record<string, string>)[s] ?? s;
/** The store's own state, as every store has it (draft, sent, open, refused, paused). */
export const storeStateWord = (s: string, t: Tr): string => ({ draft: t(K + 'ss_draft', 'Not sent yet'), sent: t(K + 'ss_sent', 'Under review'), open: t(K + 'ss_open', 'Open'), refused: t(K + 'ss_refused', 'Not accepted'), paused: t(K + 'ss_paused', 'Paused') } as Record<string, string>)[s] ?? s;
export const DONE_STATES = new Set(['came', 'cancelled', 'refunded', 'no', 'missed']);

/** What a press on a step does, in plain words; the server decides which steps this side may press now (view.moves). */
export const moveWord = (m: string, t: Tr): string => ({
  accept: t(K + 'mv_accept', 'Accept this quote'), change: t(K + 'mv_change', 'Ask for a change'), cancel: t(K + 'mv_cancel', 'Cancel'), paid: t(K + 'mv_paid', 'I paid'), review: t(K + 'mv_review', 'Write a review'),
  yes: t(K + 'mv_yes', 'Accept the booking'), no: t(K + 'mv_no', 'Decline'), quote: t(K + 'mv_quote', 'Send a quote'), prep: t(K + 'mv_prep', 'Preparation started'), ready: t(K + 'mv_ready', 'Ready'), start: t(K + 'mv_start', 'Serving started'), done: t(K + 'mv_done', 'Completed'),
  got: t(K + 'mv_got', 'Payment received'), gotNo: t(K + 'mv_gotno', 'Nothing has reached me'), dispute: t(K + 'mv_dispute', 'Raise a dispute'), cancelYes: t(K + 'mv_cancelyes', 'Agree to cancel'), cancelNo: t(K + 'mv_cancelno', 'Keep the booking'), reply: t(K + 'mv_reply', 'Reply to the review'), refunded: t(K + 'mv_refunded', 'Refund sent') } as Record<string, string>)[m] ?? m;
/** Steps that need a yes before they go, because they end or change money. */
export const ASKS_FIRST = new Set(['cancel', 'no', 'dispute', 'accept', 'paid', 'got', 'cancelYes', 'refunded', 'done']);
/** Steps that take typed words with them. */
export const WANTS_NOTE = new Set(['change', 'quote', 'cancel', 'no', 'dispute', 'gotNo', 'cancelNo', 'reply']);

export const lineWord = (key: string, t: Tr): string => ({
  veg_food: t(K + 'ln_veg', 'Veg food'), nonveg_food: t(K + 'ln_nonveg', 'Non-veg food'), extra_items: t(K + 'ln_extra_items', 'Extra items'), beverages: t(K + 'ln_beverages', 'Drinks'), live_counters: t(K + 'ln_live', 'Live counters'), slab_adjust: t(K + 'ln_slab', 'Group-size price change'),
  extra_guests: t(K + 'ln_extra_guests', 'Extra guests'), serving_staff: t(K + 'ln_serving', 'Serving staff'), chef_kitchen: t(K + 'ln_chef', 'Chef and kitchen team'), supervisor: t(K + 'ln_supervisor', 'Supervisor'), setup: t(K + 'ln_setup', 'Set-up'), cleanup: t(K + 'ln_cleanup', 'Clean-up'),
  delivery: t(K + 'ln_delivery', 'Delivery'), travel: t(K + 'ln_travel', 'Travel'), vehicle: t(K + 'ln_vehicle', 'Vehicle'), equipment: t(K + 'ln_equipment', 'Equipment'), special: t(K + 'ln_special', 'Special requests'), discount: t(K + 'ln_discount', 'Discount'), booking_fee: t(K + 'ln_booking_fee', 'Booking fee'),
  fee_buyer: t(K + 'ln_fee_buyer', 'LoopVib fee'), fee_store: t(K + 'ln_fee_store', 'LoopVib fee (provider side)'), commission: t(K + 'ln_commission', 'LoopVib commission'), gst: t(K + 'ln_gst', 'GST'), advance: t(K + 'ln_advance', 'Advance'), balance: t(K + 'ln_balance', 'Balance'), refund: t(K + 'ln_refund', 'Refund'),
  decoration: t(K + 'ln_decoration', 'Decoration'), venue: t(K + 'ln_venue', 'Venue'), stage_sound: t(K + 'ln_stage_sound', 'Stage, lights and sound'), photo_video: t(K + 'ln_photo_video', 'Photo and video'), makeup: t(K + 'ln_makeup', 'Make-up'), transport: t(K + 'ln_transport', 'Transport'), rituals: t(K + 'ln_rituals', 'Rituals'), entertainment: t(K + 'ln_entertainment', 'Music and entertainment') } as Record<string, string>)[key] ?? key;
export const groupWord = (g: string, t: Tr): string => ({ beverages: t(K + 'ln_beverages', 'Drinks'), live_counters: t(K + 'ln_live', 'Live counters'), equipment: t(K + 'ln_equipment', 'Equipment'), setup: t(K + 'ln_setup', 'Set-up'), cleanup: t(K + 'ln_cleanup', 'Clean-up'), delivery: t(K + 'ln_delivery', 'Delivery'),
  decoration: t(K + 'ln_decoration', 'Decoration'), venue: t(K + 'ln_venue', 'Venue'), stage: t(K + 'g_stage', 'Stage'), lighting: t(K + 'g_lighting', 'Lights'), sound: t(K + 'g_sound', 'Sound'), photo: t(K + 'g_photo', 'Photo'), video: t(K + 'g_video', 'Video'), makeup: t(K + 'ln_makeup', 'Make-up'), invitations: t(K + 'g_invitations', 'Invitations'),
  transport: t(K + 'ln_transport', 'Transport'), priest: t(K + 'g_priest', 'Priest'), music: t(K + 'g_music', 'Music'), anchor: t(K + 'g_anchor', 'Anchor'), flowers: t(K + 'g_flowers', 'Flowers'), other: t(K + 'g_other', 'Other') } as Record<string, string>)[g] ?? g;
export const perWord = (p: Item['per'], t: Tr): string => ({ event: t(K + 'per_event', 'for the event'), unit: t(K + 'per_unit', 'each'), hour: t(K + 'per_hour', 'an hour'), guest: t(K + 'per_guest', 'a guest') } as Record<string, string>)[p] ?? p;
export const deadlineWord = (k: string, t: Tr): string => ({ menuFinal: t(K + 'dl_menu', 'Menu final by'), guestsFinal: t(K + 'dl_guests', 'Guest count final by'), advanceBy: t(K + 'dl_advance', 'Advance by'), finalBy: t(K + 'dl_final', 'Balance by'), prepStart: t(K + 'dl_prep', 'Preparation starts'),
  arrive: t(K + 'dl_arrive', 'Arrives'), setupDone: t(K + 'dl_setup', 'Set-up done'), serveFrom: t(K + 'dl_serve_from', 'Serving from'), serveTo: t(K + 'dl_serve_to', 'Serving until'), cleanupBy: t(K + 'dl_cleanup', 'Cleaned up by') } as Record<string, string>)[k] ?? k;
export const aspectWord = (a: string, t: Tr): string => ({ food: t(K + 'as_food', 'Food'), taste: t(K + 'as_taste', 'Taste'), quantity: t(K + 'as_quantity', 'Quantity'), hygiene: t(K + 'as_hygiene', 'Hygiene'), timeliness: t(K + 'as_time', 'On time'), staff: t(K + 'as_staff', 'Staff'), serving: t(K + 'as_serving', 'Serving'), setup: t(K + 'as_setup', 'Set-up'), overall: t(K + 'as_overall', 'Overall') } as Record<string, string>)[a] ?? a;
export const roleWord = (r: string, t: Tr): string => ({ owner: t(K + 'r_owner', 'Owner'), manager: t(K + 'r_manager', 'Manager'), head_chef: t(K + 'r_head_chef', 'Head chef'), chef: t(K + 'r_chef', 'Chef'), kitchen: t(K + 'r_kitchen', 'Kitchen helper'), server: t(K + 'r_serving', 'Server'), serving: t(K + 'r_serving', 'Server'), cleanup: t(K + 'r_cleanup', 'Clean-up'), supervisor: t(K + 'r_supervisor', 'Supervisor'), delivery: t(K + 'r_delivery', 'Delivery'), setup: t(K + 'r_setup', 'Set-up and clean-up') } as Record<string, string>)[r] ?? r;

/** The steps of the booking wizard, in order; `at` says which one a Need has reached. */
export const STEPS = ['event', 'when', 'where', 'guests', 'food', 'staff', 'review'] as const;
export type Step = typeof STEPS[number];
export const stepWord = (s: Step, t: Tr): string => ({ event: t(K + 'sp_event', 'Event'), when: t(K + 'sp_when', 'Day and time'), where: t(K + 'sp_where', 'Place'), guests: t(K + 'sp_guests', 'Guests'), food: t(K + 'sp_food', 'Food'), staff: t(K + 'sp_staff', 'Staff and services'), review: t(K + 'sp_review', 'Price') } as Record<Step, string>)[s];
const timeOk = (s: string) => /^([01]\d|2[0-3]):[0-5]\d$/.test(s);
/** Which steps are complete. A planner's "food" step is its items; a custom menu needs at least one dish. */
export const doneSteps = (n: Partial<Need>, kind: Kind | null | undefined): Record<Step, boolean> => ({
  event: !!n.event, when: !!n.day && timeOk(n.from ?? '') && timeOk(n.until ?? '') && (n.from ?? '') < (n.until ?? ''), where: /^\d{6}$/.test(n.pin ?? '') || (n.lat != null && n.lng != null),
  guests: guestsOf(n.guests ?? { veg: 0, nonveg: 0 }) > 0, food: showsItems(kind) ? !!(n.items && n.items.length) : !!(n.menuId || n.packageId || (n.custom && n.custom.length)), staff: true, review: false });
export const firstOpen = (n: Partial<Need>, kind: Kind | null | undefined): Step => { const d = doneSteps(n, kind); return STEPS.find(s => s !== 'review' && s !== 'staff' && !d[s]) ?? 'review'; };
export const canPrice = (n: Partial<Need>, kind: Kind | null | undefined): boolean => { const d = doneSteps(n, kind); return d.event && d.when && d.where && d.guests && d.food; };

/** The search address of the Find page, from its filters; empty filters stay away. */
export const providersQuery = (f: Partial<{ q: string; pin: string; lat: number; lng: number; event: string; cuisine: string; diet: string; style: string; guests: number; veg: Veg; day: string; budget: number; sort: 'near' | 'price' | 'stars'; kind: Kind }>): string => {
  const p: string[] = [];
  const add = (k: string, v: unknown) => { if (v !== undefined && v !== null && v !== '' && v !== 0) p.push(`${k}=${encodeURIComponent(String(v))}`); };
  add('q', f.q?.trim()); if (f.lat != null && f.lng != null) { add('lat', f.lat); add('lng', f.lng); } else add('pin', f.pin);
  add('event', f.event); add('cuisine', f.cuisine); add('diet', f.diet); add('style', f.style); add('guests', f.guests); add('veg', f.veg); add('day', f.day); add('budget', f.budget); add('sort', f.sort); add('kind', f.kind);
  return '/catering/providers' + (p.length ? '?' + p.join('&') : '');
};

/** The lines a side sees: the customer never sees the provider's own fee and commission (they are "included"). */
export const linesFor = (lines: Line[], side: 'customer' | 'provider'): Line[] => (side === 'customer' ? lines.filter(l => l.payer === 'customer') : lines);
export const toWord = (l: Line, t: Tr): string => (l.to === 'loopvib' ? t(K + 'to_loopvib', 'to LoopVib') : t(K + 'to_provider', 'to the provider'));

/** The newest quote first; the one the customer is asked to accept is the last one sent. */
export const openQuote = (qs: Quote[], now = 0): Quote | null => [...qs].reverse().find(q => q.state === 'sent' && (!now || !q.until || q.until > now)) ?? null;
/** The lowest price a guest a menu names, for its card; null when the menu is quote-only. */
export const menuFrom = (m: Menu): number | null => { const v = [m.perGuest?.veg, m.perGuest?.nonveg].filter((x): x is number => x != null); return v.length ? Math.min(...v) : null; };
/** HH:MM of a moment, for the booking's times (they come as milliseconds). */
export const hhmm = (ms: number | null | undefined): string => (ms ? clockTime(ms) : '—');
export const stars = (n: number): number => Math.min(5, Math.max(1, Math.round(n)));
