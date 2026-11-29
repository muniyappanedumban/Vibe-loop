// One checkout: what the sheet knows and says. Pure: no screen, no payment call, no timer, so every rule is tested (test/checkout.test.ts).
// Rules: only the server's order answer makes a payment paid; coming back from the payment page proves nothing. After an answer was lost the
// same purchase is sent again with the same key, so it can't become two orders; a new key only after the server's own code says the old one is over. Nobody is told "nothing was charged" unless the server refused.
// No gateway is ever named: a server text that names one is not shown.
import { inr } from './locale';
export type OrderStatus = 'pending' | 'paid' | 'failed' | 'refunded' | 'cancelled' | 'expired';
export type Order = { id: string; label: string; amount: number; currency: string; status: OrderStatus; testMode: boolean; canRetry: boolean; restartRoute?: string | null; statusNote?: string | null; paidAt?: number | null };
export type Step = 'idle' | 'starting' | 'ready' | 'paying' | 'confirming' | 'paid' | 'failed' | 'expired' | 'cancelled' | 'refunded' | 'unsure' | 'notFound' | 'refused' | 'offline';
export type State = { step: Step; key: string | null; orderId: string | null; payUrl: string | null; testMode: boolean; order: Order | null; note: string | null; openedAt: number | null; polls: number; kept: boolean; stale: boolean };
export type Fail = { status: number; code?: string; orderId?: string | null; detail?: string };
export type Event =
  | { t: 'pay'; key: string } | { t: 'kept'; key: string } | { t: 'keepFailed' } | { t: 'created'; orderId?: unknown; payUrl?: unknown; status?: unknown; testMode?: unknown } | { t: 'createFailed'; fail: Fail }
  | { t: 'opened'; now: number } | { t: 'openFailed' } | { t: 'returned' } | { t: 'order'; order: unknown; via?: 'read' | 'check' } | { t: 'startAgain'; key: string } | { t: 'orderFailed'; fail: Fail } | { t: 'polled' } | { t: 'again'; payUrl?: unknown; now?: number } | { t: 'reset' };

export const START: State = { step: 'idle', key: null, orderId: null, payUrl: null, testMode: false, order: null, note: null, openedAt: null, polls: 0, kept: false, stale: false };
const ID = /^[A-Za-z0-9_-]{3,40}$/;
export const orderId = (v: unknown): string | null => (typeof v === 'string' && ID.test(v) ? v : null);

/** The payment page may only be an https page without a user name in it. `allow`: the http sandbox of a development server, if any. */
export function payUrl(v: unknown, allow?: string | null): string | null {
  if (typeof v !== 'string' || v.length > 2000 || /[\s\\\u0000-\u001f]/.test(v)) return null;
  const m = /^(https?):\/\/([^/?#]+)([/?#]|$)/i.exec(v); if (!m || m[2].includes('@')) return null;
  if (m[1].toLowerCase() === 'https') return v;
  return allow && v.startsWith(allow.replace(/\/+$/, '') + '/') ? v : null;
}

/** vibeloop://open/PaymentResult?orderId=… : only the order's id is read. Whatever else the address claims (status, amount) is ignored. */
export function returnedOrder(url: unknown): string | null {
  if (typeof url !== 'string') return null;
  const m = /^vibeloop:\/\/open\/PaymentResult\/?\?([^#]*)/i.exec(url); if (!m) return null;
  const got = m[1].split('&').filter(p => p.startsWith('orderId=')); if (got.length !== 1) return null;   // two ids: refuse to choose
  try { return orderId(decodeURIComponent(got[0].slice(8))); } catch { return null; }
}

const NAMES = /razor\s*pay|cash\s*free|pay\s*u\b|payu(money)?|stripe|sandbox/i;
/** A server sentence for the user, or null when it is missing, too long or names a gateway. */
export const words = (v: unknown): string | null => (typeof v === 'string' && v.trim() && v.length <= 300 && !NAMES.test(v) ? v.trim() : null);

const STATUSES: readonly string[] = ['pending', 'paid', 'failed', 'refunded', 'cancelled', 'expired'];
/** The server's order, or null when it isn't one for this checkout. An unknown status counts as pending: never as paid, never as failed. */
export function readOrder(v: any, expect: string | null): Order | null {
  const id = orderId(v?.id); if (!id || (expect && id !== expect)) return null;
  if (!Number.isInteger(v.amount) || v.amount < 0) return null;
  return { id, label: words(v.label) ?? 'Payment', amount: v.amount, currency: typeof v.currency === 'string' ? v.currency : 'INR', status: STATUSES.includes(v.status) ? v.status : 'pending', testMode: v.testMode === true,
    canRetry: v.canRetry === true && v.status === 'pending', restartRoute: typeof v.restartRoute === 'string' ? v.restartRoute : null, statusNote: words(v.statusNote), paidAt: Number.isFinite(v.paidAt) ? v.paidAt : null };
}

const SETTLED: readonly Step[] = ['paid', 'refunded'];
const END: Partial<Record<OrderStatus, Step>> = { paid: 'paid', refunded: 'refunded', failed: 'failed', expired: 'expired', cancelled: 'cancelled' };
const unsureFail = (f: Fail) => !f.status || f.status >= 500 || f.status === 408;

export function next(s: State, e: Event): State {
  switch (e.t) {
    case 'reset': return START;
    case 'pay': {
      if (s.step === 'starting') return s;                                                      // a double tap
      if (s.orderId && !['failed', 'expired', 'cancelled', 'refused', 'paid', 'refunded'].includes(s.step)) return s;   // one is open: continue that one
      return { ...START, step: 'starting', key: s.key && (s.step === 'offline' || s.step === 'unsure' || s.step === 'refused') ? s.key : e.key };   // the same try keeps its key
    }
    case 'startAgain': return s.stale && s.step !== 'notFound' ? { ...START, step: 'starting', key: e.key } : s;   // the person chose it, after the warning
    case 'kept': return s.step === 'starting' && e.key === s.key ? { ...s, kept: true } : s;
    case 'keepFailed': return s.step === 'starting' && !s.kept ? { ...START, step: 'refused', note: 'This phone could not save the payment, so it was not started. Free some space and try again.' } : s;
    case 'created': {
      if (!canSend(s)) return s;
      const id = orderId(e.orderId); if (!id) return { ...s, step: 'unsure', note: null };
      if (e.status === 'paid') return { ...s, step: 'confirming', orderId: id, testMode: e.testMode === true };   // already paid (a retry): the order says so, not this answer
      const url = payUrl(e.payUrl); return { ...s, orderId: id, payUrl: url, testMode: e.testMode === true, step: url ? 'ready' : 'unsure', note: null };
    }
    case 'createFailed': {
      if (!canSend(s)) return s; const f = e.fail, id = orderId(f.orderId), note = words(f.detail);
      if (f.code === 'order_unresolved') return { ...s, step: 'unsure', orderId: id, note };
      if (f.code === 'refused' || f.code === 'order_closed') return { ...START, step: 'refused', note };          // the server's own clear no: a new try gets a new key
      if (f.code === 'key_reused') return { ...START, step: 'refused', note: 'What you are buying has changed. Check the amount, then pay again.' };
      if (!f.status) return { ...s, step: 'offline', note: null };
      return unsureFail(f) ? { ...s, step: 'unsure', orderId: id, note } : { ...s, step: 'refused', note };       // also a 502 without our code (a proxy), and 429: the same key
    }
    case 'opened': return s.step === 'ready' && s.payUrl ? { ...s, step: 'paying', openedAt: e.now, polls: 0 } : s;
    case 'openFailed': return s.step === 'ready' || s.step === 'paying' ? { ...s, step: 'ready', note: 'The payment page could not be opened. Please try again.' } : s;
    case 'returned': return s.step === 'paying' ? { ...s, step: 'confirming', polls: 0 } : s;
    case 'polled': return { ...s, polls: s.polls + 1 };
    case 'again': {
      if (!s.orderId || SETTLED.includes(s.step)) return s;
      if (e.payUrl === undefined) return { ...s, step: s.step === 'paying' ? 'paying' : 'confirming', polls: 0 };
      const url = payUrl(e.payUrl); return url ? { ...s, payUrl: url, step: 'ready', note: null } : s;
    }
    case 'order': {
      const o = readOrder(e.order, s.orderId); if (!o || !s.orderId) return s;
      if (s.step === 'refunded' && o.status !== 'refunded') return s;
      if (s.step === 'paid' && o.status !== 'refunded' && o.status !== 'paid') return s;                          // a late, older answer
      const end = END[o.status]; const base = { ...s, order: o, testMode: o.testMode, note: o.statusNote ?? null, stale: false };
      if (end) return { ...base, step: end, payUrl: null };
      // The page can't be reopened and, after the person asked, the server still only says pending and has nothing to add: it was probably left.
      base.stale = !o.canRetry && !o.statusNote && (e.via === 'check' || s.stale);
      return { ...base, step: o.statusNote ? 'unsure' : s.step === 'paying' || s.step === 'ready' ? s.step : 'confirming' };
    }
    case 'orderFailed': {
      if (SETTLED.includes(s.step)) return s;
      if (e.fail.status === 404) return { ...s, step: 'notFound', note: null, payUrl: null };
      return s;                                                                                                     // a failed look changes nothing
    }
  }
}

// ---- when to look ----
export const FAST_MS = 2_500, SLOW_MS = 5_000, FAST_N = 6, MAX_POLLS = 28;   // about two minutes, then "Check again" only
/** Milliseconds until the next look, or null: don't look by itself. */
export function pollIn(s: State): number | null {
  if (!s.orderId || s.stale || !(s.step === 'confirming' || s.step === 'paying' || s.step === 'unsure') || s.polls >= MAX_POLLS) return null;
  return s.step === 'unsure' ? SLOW_MS * 2 : s.polls < FAST_N ? FAST_MS : SLOW_MS;
}
/** Coming back to the app, or the return link: ask the server to ask the gateway (it does so at most every 10 s), else just read. */
export const look = (s: State, why: 'timer' | 'returned' | 'button'): 'check' | 'read' | null => (!s.orderId || ['idle', 'starting'].includes(s.step) ? null : s.step === 'notFound' ? (why === 'button' ? 'check' : null) : why === 'timer' ? 'read' : SETTLED.includes(s.step) ? 'read' : 'check');

// ---- what it says ----
export type View = { title: string; text: string; tone: 'wait' | 'good' | 'bad' | 'plain'; busy: boolean; buttons: ('pay' | 'open' | 'check' | 'restart' | 'receipt' | 'close' | 'startAgain')[] };
const LEFT = 'We haven’t received this payment and its page can’t be opened again. If you paid, don’t start again: check first, or contact support with the reference below.';
const TEST = ' Test mode: no real money moves.';
export function view(s: State): View {
  if (s.stale && ['ready', 'paying', 'confirming', 'unsure'].includes(s.step)) return { title: 'Not confirmed', text: LEFT + (s.testMode ? TEST : ''), tone: 'plain', busy: false, buttons: ['check', 'startAgain', 'close'] };
  const n = s.note, t = (x: string) => (s.testMode ? x + TEST : x), reopen = s.order ? s.order.canRetry : !!s.payUrl;
  switch (s.step) {
    case 'idle': return { title: 'Pay', text: '', tone: 'plain', busy: false, buttons: ['pay', 'close'] };
    case 'starting': return { title: 'Starting your payment', text: '', tone: 'wait', busy: true, buttons: [] };
    case 'ready': return { title: 'Ready to pay', text: t(n ?? 'Choose a UPI app or a card on the secure payment page. You come back here when it is done.'), tone: 'plain', busy: false, buttons: ['open', 'close'] };
    case 'paying': return { title: 'Waiting for your payment', text: t('Finish the payment on the payment page. This screen updates by itself.'), tone: 'wait', busy: true, buttons: reopen ? ['open', 'check', 'close'] : ['check', 'close'] };
    case 'confirming': return { title: 'Checking your payment', text: t('We confirm a payment only when our server has checked it. This usually takes a few seconds.'), tone: 'wait', busy: s.polls < MAX_POLLS, buttons: reopen ? ['check', 'open', 'close'] : ['check', 'close'] };
    case 'paid': return { title: 'Payment confirmed', text: t(s.order ? `${inr(s.order.amount)} for ${s.order.label}.` : ''), tone: 'good', busy: false, buttons: ['receipt', 'close'] };
    case 'refunded': return { title: 'Payment refunded', text: t('The money goes back to the account you paid from.'), tone: 'plain', busy: false, buttons: ['receipt', 'close'] };
    case 'failed': return { title: 'Payment not completed', text: t(n ?? 'If money left your account, don’t pay again yet: check here first, or contact support with the reference below.'), tone: 'bad', busy: false, buttons: ['check', 'restart', 'close'] };
    case 'expired': return { title: 'Payment page expired', text: t(n ?? 'Start again from what you were buying. If money left your account, contact support with the reference below.'), tone: 'bad', busy: false, buttons: ['check', 'restart', 'close'] };
    case 'cancelled': return { title: 'Payment cancelled', text: t(n ?? 'Start again whenever you like.'), tone: 'plain', busy: false, buttons: ['restart', 'close'] };
    case 'unsure': return { title: 'Still confirming', text: t(n ?? 'We couldn’t confirm this payment yet. If money left your account, don’t pay again: check here first.'), tone: 'wait', busy: false, buttons: s.orderId ? ['check', 'close'] : ['pay', 'close'] };
    case 'notFound': return { title: 'Payment not found', text: 'We couldn’t find this payment in this account. If you paid from another account, switch to it.', tone: 'bad', busy: false, buttons: ['check', 'close'] };
    case 'refused': return { title: 'Payment not started', text: n ?? 'The payment could not be started. Please try again.', tone: 'bad', busy: false, buttons: ['pay', 'close'] };
    case 'offline': return { title: 'No connection', text: 'Connect and try again. Trying again can’t charge you twice.', tone: 'bad', busy: false, buttons: ['pay', 'close'] };
  }
}
/** One Idempotency-Key per try to buy something (8 to 100 characters). Refuses weak randomness: a repeated key would meet an old payment. */
export function newKey(random: () => string): string {
  const x = String(random()).replace(/[^A-Za-z0-9]/g, ''); if (x.length < 16 || new Set(x).size < 6) throw new Error('weak randomness');
  return 'pay_' + x.slice(0, 64);
}

// ---- kept on the phone, before the first send ----
// The key must outlive the sheet, the app and an account switch: if the answer was lost, only the same key lets the server see it is the same try.
export type What = { kind: string; ref: string; creatorId?: string | null; amount?: number | null; currency?: string; note?: string | null };
/** What "the same purchase" is. As on the server, the amount counts only when the payer chose it. */
export const whatKey = (w: What): string => JSON.stringify([w.kind, w.ref, w.creatorId ?? '', w.kind === 'tip' || w.kind === 'ad_topup' ? w.amount ?? '' : '', w.currency ?? 'INR', (w.note ?? '').slice(0, 200)]);
export type Kept = { v: 1; account: string; what: string; key: string; orderId: string | null; at: number };
export const KEEP_MS = 30 * 86_400_000;
const KEY = /^pay_[A-Za-z0-9]{16,64}$/;
/** Nothing may be sent before the key is on the phone. */
export const canSend = (s: State): boolean => s.step === 'starting' && s.kept && !!s.key;
/** What to keep after this state: a record to write, null to remove it, undefined to leave what is there. */
export function keep(s: State, account: string, w: What, now: number): Kept | null | undefined {
  if (['paid', 'refunded', 'failed', 'expired', 'cancelled'].includes(s.step)) return null;
  if (s.step === 'refused' && !s.key) return null;                               // refused, order_closed, key_reused
  return s.key ? { v: 1, account, what: whatKey(w), key: s.key, orderId: s.orderId, at: now } : undefined;   // idle (a closed sheet) keeps the record
}
/** Opening the sheet: continue what this account started for this purchase, or start clean. */
export function resume(v: any, account: string, w: What, now: number): State {
  if (!v || v.v !== 1 || !account || v.account !== account || v.what !== whatKey(w) || typeof v.key !== 'string' || !KEY.test(v.key) || !Number.isFinite(v.at) || now - v.at > KEEP_MS) return START;
  const id = orderId(v.orderId); return { ...START, key: v.key, orderId: id, step: id ? 'confirming' : 'unsure' };
}
