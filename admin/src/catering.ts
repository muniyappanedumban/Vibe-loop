// Catering & Events admin tab set (owner 28 Dec; switch `catering`, OFF): the words and small sums the tabs use. Pure, no React, so test/catering.test.ts can hold them.
// Server routes are vibeloop5's (backend/app/catering_routes.py, /admin/catering/*); both provider kinds go through the same routes with `kind`.

export const TABS = [['overview', 'Overview'], ['providers', 'Providers'], ['kinds', 'Kinds'], ['licences', 'Licences'], ['bookings', 'Bookings'], ['money', 'Money'], ['audit', 'Audit']] as const;
export type Tab = (typeof TABS)[number][0];
export const KINDS = [['', 'Caterers and event planners'], ['catering', 'Caterers'], ['event_plan', 'Event planners']] as const;
export type Kind = '' | 'catering' | 'event_plan';
export const kindWord = (k: string | null | undefined): string => k === 'event_plan' ? 'Event planner' : k === 'catering' ? 'Caterer' : '';

/** Booking states (≤10 letters on the server) in plain words; the server sends its own line as `says`, this is for filters and the overview. */
export const STATE_WORDS: Record<string, string> = {
  asked: 'Asked', quoteNeed: 'Quote needed', quoteSent: 'Quote sent', approval: 'Waiting for the customer', pay: 'Advance due', paying: 'Payment said, provider to confirm', yes: 'Confirmed',
  prep: 'In preparation', ready: 'Ready', going: 'In progress', came: 'Completed', cancelAsk: 'Cancellation asked', cancelled: 'Cancelled', refundDue: 'Refund pending', refunded: 'Refunded',
  disputed: 'Disputed', no: 'The provider can’t', missed: 'Missed',
};
export const stateWord = (s: string, says?: string | null): string => says || STATE_WORDS[s] || s;
/** Provider (store) states as the shop keeps them, in the words of this desk. */
export const PROVIDER_WORDS: Record<string, string> = { draft: 'Pending', sent: 'Under review', open: 'Approved', refused: 'Rejected', paused: 'Suspended' };
export const providerWord = (s: string, reason?: string | null): string => (PROVIDER_WORDS[s] ?? s) + (s === 'sent' && reason ? ' · more info asked' : '');

/** What staff may press on a booking here (POST /admin/catering/bookings/{bid}/{step}); every press carries a note, which is the reason in the audit. */
export const STEPS: [string, string, string][] = [
  ['outsideYes', 'Paid outside: confirm', 'The customer paid the provider directly and the evidence is fine. LoopVib’s fee stays owed by the provider.'],
  ['outsideNo', 'Paid outside: no', 'The evidence does not show the payment. The booking stays as it is.'],
  ['refund', 'Start a refund', 'Puts the booking on refund pending. Money moves only through the payments desk.'],
  ['refunded', 'Mark refunded', 'Only after the payments desk shows the money went back.'],
  ['disputeClose', 'Close the dispute', 'Both sides were heard. Say how it was settled.'],
  ['cancel', 'Cancel', 'Cancels for the customer and the provider; the cancellation rule decides what stays.'],
];
/** The steps that make sense in a state, as the server rules them (catering_routes.admin_step); the server decides for real, this hides the clearly wrong buttons. */
export const stepsFor = (state: string, said: boolean): string[] => {
  const out: string[] = [];
  if (said) out.push('outsideYes', 'outsideNo');
  if (['cancelled', 'came', 'disputed', 'cancelAsk'].includes(state)) out.push('refund');
  if (state === 'refundDue') out.push('refunded');
  if (state === 'disputed') out.push('disputeClose');
  if (!['cancelled', 'refunded', 'refundDue', 'came', 'no', 'missed'].includes(state)) out.push('cancel');
  return out;
};

/** The admin-edited lists (GET|PUT /admin/catering/kinds): key, title, one line, and whether the server keeps id → name (dict) or names only (list). Names only, no money. */
export const LISTS: [string, string, string, 'dict' | 'list'][] = [
  ['events', 'Event types', 'Wedding, engagement, birthday, corporate, house function…', 'dict'], ['styles', 'Serving styles', 'Buffet, served at the table, live counters…', 'dict'], ['diets', 'Diets', 'Jain, vegan, eggless, no nuts…', 'dict'],
  ['services', 'Services', 'Delivery, set-up, serving, clean-up, equipment…', 'dict'], ['roles', 'Team roles', 'Manager, head chef, chef, server, supervisor…', 'dict'],
  ['cuisines', 'Cuisines', 'South Indian, North Indian, Chettinad…', 'list'], ['galleryKinds', 'Gallery kinds', 'Logo, kitchen, veg, non-veg, buffets, events, past work', 'list'], ['aspects', 'Review aspects', 'Food, taste, quantity, hygiene, timeliness, staff, serving, set-up, overall', 'list'], ['types', 'Provider types', 'Individual, company, event caterer, restaurant, home-based, event planner', 'list'],
];
export type Dict = Record<string, string>;
/** One line per name in the box. A dict list shows its names; the ids stay behind. */
export const linesOf = (xs: Dict | string[] | undefined): string => !xs ? '' : Array.isArray(xs) ? xs.join('\n') : Object.values(xs).join('\n');
/** An id for a new name: letters and digits, underscores between, ≤20, unique against the ids in use. */
export const idFor = (name: string, used: Set<string>): string => {
  const base = name.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 20) || 'x'; let id = base, n = 2;
  while (used.has(id)) { id = `${base.slice(0, 20 - String(n).length)}${n}`; n++; }
  return id;
};
/** Names typed back into the server's form: a dict keeps the id of a name it already has (by name, any case) and makes ids for new names; a list is names only. Empty and repeated lines go. */
export const namesOf = (text: string, was: Dict | string[] | undefined, form: 'dict' | 'list'): Dict | string[] => {
  const names: string[] = []; const seen = new Set<string>();
  for (const raw of text.split('\n')) { const n = raw.trim().replace(/\s+/g, ' ').slice(0, 40); const k = n.toLowerCase(); if (!n || seen.has(k)) continue; seen.add(k); names.push(n); }
  if (form === 'list') return names;
  const old = was && !Array.isArray(was) ? was : {}; const byName = new Map(Object.entries(old).map(([id, nm]) => [nm.trim().toLowerCase(), id])); const used = new Set<string>(Object.keys(old)); const out: Dict = {};
  for (const n of names) { const id = byName.get(n.toLowerCase()) ?? idFor(n, used); used.add(id); out[id] = n; }
  return out;
};
export const nameIn = (xs: Dict | string[] | undefined, id: string): string => !xs || Array.isArray(xs) ? id : xs[id] ?? id;
/** Guest-count bands as "from-to" lines ("1-25", "1001-" for the open top). Sorted, touching, no overlap, or the problem is said. */
export const slabLines = (slabs: [number, number | null][] | undefined): string => (slabs ?? []).map(([a, b]) => b == null ? `${a}-` : `${a}-${b}`).join('\n');
export const slabsOf = (text: string): { slabs: [number, number | null][]; problem: string | null } => {
  const slabs: [number, number | null][] = [];
  for (const raw of text.split('\n')) { const t = raw.trim(); if (!t) continue; const m = /^(\d+)\s*-\s*(\d*)$/.exec(t); if (!m) return { slabs: [], problem: `"${t}" is not from-to, like 26-50` }; slabs.push([Number(m[1]), m[2] ? Number(m[2]) : null]); }
  if (!slabs.length || slabs.length > 20) return { slabs: [], problem: 'Between 1 and 20 bands' };
  slabs.sort((a, b) => a[0] - b[0]);
  for (let i = 0; i < slabs.length; i++) { const [a, b] = slabs[i]; if (b != null && b < a) return { slabs: [], problem: `${a}-${b} ends before it starts` }; if (i && slabs[i - 1][1] !== a - 1) return { slabs: [], problem: `A gap or overlap before ${a}` }; if (b == null && i !== slabs.length - 1) return { slabs: [], problem: `Only the last band may be open (${a}-)` }; }
  return { slabs, problem: null };
};
/** Staffing suggestion table: style id → role id → guests one person serves. */
export type Staffing = Record<string, Record<string, number>>;
export const staffingRows = (s: Staffing | undefined, styles: Dict | undefined, roles: Dict | undefined): [string, string, number | ''][] =>
  Object.keys(styles ?? {}).flatMap(st => Object.keys(roles ?? {}).map(r => [st, r, s?.[st]?.[r] ?? ''] as [string, string, number | '']));
export const withStaffing = (s: Staffing | undefined, style: string, role: string, perOne: string): Staffing => {
  const n = Math.min(10_000, Math.max(0, Math.floor(Number(perOne) || 0))); const out: Staffing = { ...(s ?? {}), [style]: { ...(s?.[style] ?? {}) } };
  if (n > 0) out[style][role] = n; else delete out[style][role];
  if (!Object.keys(out[style]).length) delete out[style];
  return out;
};

/** Licences tab (owner 13:30): which paper types each module SHOWS to customers (shown yes/no; the papers themselves and what is asked or needed live on the paper rules desk), and one footer line per module. */
export const MODULES: [string, string][] = [['catering', 'Catering'], ['event_plan', 'Event planners'], ['restaurant', 'Restaurants'], ['shop', 'Shop']];
export const PAPERS: [string, string][] = [['fssai', 'FSSAI licence or registration'], ['gstin', 'GST number'], ['udyam', 'Udyam'], ['business_reg', 'Business registration'], ['regulator_licence', 'Licence for this kind'], ['professional_licence', 'Professional licence'], ['shop_proof', 'Photo of the shop']];
export type Licences = Record<string, Record<string, boolean>>;
export type Footer = Record<string, { text: string; on: boolean }>;
export const FOOTER_MOST = 600;
export const shown = (l: Licences | undefined, module: string, paper: string): boolean => l?.[module]?.[paper] === true;
export const withShown = (l: Licences | undefined, module: string, paper: string, yes: boolean): Licences => ({ ...(l ?? {}), [module]: { ...(l?.[module] ?? {}), [paper]: yes } });
export const footerOf = (f: Footer | undefined, module: string): { text: string; on: boolean } => f?.[module] ?? { text: '', on: false };
/** The line is trimmed to its most; switched on with no text is not a footer, so `on` falls back to false. */
export const withFooter = (f: Footer | undefined, module: string, v: { text?: string; on?: boolean }): Footer => { const was = footerOf(f, module); const text = (v.text ?? was.text).replace(/\s+/g, ' ').trimStart().slice(0, FOOTER_MOST); const on = (v.on ?? was.on) && text.trim().length > 0; return { ...(f ?? {}), [module]: { text, on } }; };
export const PAPER_RULES_HREF = '#/shop?desk=ask-papers';

export const rs = (paise: number | null | undefined): string => paise == null ? 'Not set' : `₹${(paise / 100).toLocaleString('en-IN', { minimumFractionDigits: 2 })}`;
export const when = (ms: number | string | null | undefined): string => !ms ? '' : new Date(ms).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' });
export const monthNow = (d = new Date()): string => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
export const sum = (rows: { amount: number }[] | undefined): number => (rows ?? []).reduce((a, r) => a + (r.amount || 0), 0);
/** A day typed in a date box, as the server wants it: milliseconds at the start (from) or the end (until) of that day in India. */
export const dayMs = (day: string, end = false): number | null => { if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return null; const t = Date.parse(`${day}T00:00:00+05:30`); return Number.isNaN(t) ? null : end ? t + 86_400_000 : t; };
/** The kind filter as the server takes it; empty = both. */
export const kindQs = (k: Kind): string => k ? `&kind=${k}` : '';
/** Where the existing desks show the catering money rules and plans (the fee-rules desk filters by the cater_ prefix, the plans desk by the side). */
export const FEE_RULES_HREF = '#/shop?desk=fees&q=cater_';
export const PLANS_HREF = '#/shop?desk=plans&q=catering';
export const JOIN_FEES_HREF = '#/joinfees';
export const TIMES_HREF = '#/shop?desk=times&q=cater';
/** The tab and kind in the page address, so a link opens the right tab. */
export const fromHash = (hash: string): { tab: Tab; kind: Kind } => {
  const p = new URLSearchParams(hash.split('?')[1] ?? ''); const t = p.get('cat') ?? '', k = p.get('ckind') ?? '';
  return { tab: (TABS.some(([x]) => x === t) ? t : 'overview') as Tab, kind: (k === 'catering' || k === 'event_plan' ? k : '') as Kind };
};
export const PAPER_WORDS: Record<string, string> = { quotation: 'Quotation', confirmation: 'Confirmation', proforma: 'Pro forma invoice', invoice: 'Tax invoice', receipt_advance: 'Receipt, advance', receipt_final: 'Receipt, final', settlement: 'Settlement', credit_note: 'Credit note', refund: 'Refund note' };
export const paperWord = (k: string): string => PAPER_WORDS[k] ?? k;
/** A store's paper as shop_needs.look gives it: the type, how much it is wanted, and the state staff gave it. */
export const storePaper = (p: { paper?: string; name?: string; how?: string; state?: string }): string => `${p.name ?? p.paper ?? ''}${p.how === 'needed' ? ' (needed)' : ''}: ${p.state ?? 'not given'}`;
/** The payment words of a booking from its pay record (said / confirmed / outside ok). */
export const payWords = (pay: { said?: Record<string, unknown> | null; confirmed?: Record<string, unknown> | null; outsideOk?: boolean | null } | null | undefined): string => {
  if (!pay) return 'Nothing paid yet';
  const said = Object.keys(pay.said ?? {}), ok = Object.keys(pay.confirmed ?? {});
  const parts = said.map(k => `${k} ${ok.includes(k) ? 'confirmed' : 'said'}`);
  if (pay.outsideOk === true) parts.push('paid outside, confirmed by staff'); else if (pay.outsideOk === false) parts.push('paid outside: not accepted');
  return parts.join('; ') || 'Nothing paid yet';
};
