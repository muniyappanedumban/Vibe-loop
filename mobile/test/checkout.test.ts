import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { inr } from '../src/lib/locale.ts';
import * as C from '../src/lib/checkout.ts';

/** Runs the events; the key is kept on the phone right after `pay`, as the sheet must do. */
const run = (...es: C.Event[]) => es.reduce((s, e) => { const n = C.next(s, e); return e.t === 'pay' && n.key ? C.next(n, { t: 'kept', key: n.key }) : n; }, C.START);
const URL1 = 'https://pay.example/x'; const K = 'pay_key00001abcdefgh'; const O = 'ord_abc123';
const ord = (status: string, more: object = {}) => ({ id: O, label: 'Backstage Pass', amount: 9900, currency: 'INR', status, testMode: true, canRetry: status === 'pending', ...more });
const PAY: C.Event = { t: 'pay', key: K }, MADE: C.Event = { t: 'created', orderId: O, payUrl: URL1, status: 'created', testMode: true }, OPEN: C.Event = { t: 'opened', now: 1000 };
const got = (status: string, more: object = {}): C.Event => ({ t: 'order', order: ord(status, more) });
const no = (status: number, code?: string, orderId?: string, detail?: string): C.Event => ({ t: 'createFailed', fail: { status, code, orderId, detail } });

test('the usual way: start, open, come back, confirmed', () => { const st = [PAY, MADE, OPEN, { t: 'returned' } as C.Event, got('pending'), got('paid')].map((_, i, a) => run(...a.slice(0, i + 1)).step); assert.deepEqual(st, ['starting', 'ready', 'paying', 'confirming', 'confirming', 'paid']); });
test('ONLY the order makes it paid: no other event can, from any step', () => {
  const froms = [C.START, run(PAY), run(PAY, MADE), run(PAY, MADE, OPEN), run(PAY, MADE, OPEN, { t: 'returned' }), run(PAY, no(503, 'order_unresolved', O)), run(PAY, MADE, OPEN, got('failed')), run(PAY, no(0))];
  const evs: C.Event[] = [PAY, MADE, { t: 'created', orderId: O, payUrl: URL1, status: 'paid' }, no(0), no(409, 'order_closed', O), OPEN, { t: 'openFailed' }, { t: 'returned' }, { t: 'orderFailed', fail: { status: 500 } }, { t: 'polled' }, { t: 'again' }, { t: 'again', payUrl: URL1 }, { t: 'reset' },
    { t: 'order', order: ord('PAID') }, { t: 'order', order: { ...ord('paid'), id: 'ord_other1' } }, { t: 'order', order: { status: 'paid' } }, { t: 'order', order: null }, { t: 'order', order: { ...ord('paid'), amount: '9900' } }];
  for (const f of froms) for (const e of evs) assert.notEqual(C.next(f, e).step, 'paid', `${f.step} ${e.t}`);
});
test('an order answer without an order of ours changes nothing', () => assert.deepEqual(C.next(C.START, got('paid')), C.START));
test('paid stays paid whatever comes late; only a refund follows', () => {
  const p = run(PAY, MADE, OPEN, got('paid'));
  for (const s of ['pending', 'failed', 'expired', 'cancelled', 'weird']) assert.equal(C.next(p, got(s)).step, 'paid', s);
  for (const e of [{ t: 'returned' }, { t: 'openFailed' }, { t: 'again' }, { t: 'again', payUrl: URL1 }, { t: 'orderFailed', fail: { status: 404 } }, OPEN, MADE] as C.Event[]) assert.equal(C.next(p, e).step, 'paid', e.t);
  const r = C.next(p, got('refunded')); assert.equal(r.step, 'refunded'); assert.equal(C.next(r, got('paid')).step, 'refunded');
});
test('a late success after failed or expired is believed', () => { for (const s of ['failed', 'expired', 'cancelled']) assert.equal(C.next(run(PAY, MADE, OPEN, got(s)), got('paid')).step, 'paid'); });
test('an unknown status is pending', () => assert.equal(run(PAY, MADE, OPEN, { t: 'returned' }, got('authorised')).step, 'confirming'));
test('the server sees a double tap once; a lost answer is tried again with the same key', () => {
  assert.equal(C.next(run(PAY), { t: 'pay', key: 'pay_other001' }).key, K);
  for (const f of [no(0), no(500), no(502), no(503), no(504), no(408), no(429), no(400), no(401), no(403), no(404), no(409), no(502, 'something_else')]) assert.equal(C.next(run(PAY, f), { t: 'pay', key: 'pay_other001' }).key, K, JSON.stringify(f));
  for (const f of [no(502, 'refused', O), no(409, 'order_closed', O), no(409, 'key_reused', O)]) assert.equal(C.next(run(PAY, f), { t: 'pay', key: 'pay_other001' }).key, 'pay_other001', JSON.stringify(f));
  for (const f of [no(500), no(502), no(503), no(408)]) assert.equal(run(PAY, f).step, 'unsure'); for (const f of [no(429), no(400), no(502, 'refused', O)]) assert.equal(run(PAY, f).step, 'refused');
  const k = run(PAY, no(409, 'key_reused', O, 'This request was already used.')); assert.match(C.view(k).text, /Check the amount/); assert.equal(k.orderId, null);
});
test('an open order is continued, never doubled', () => { for (const s of [run(PAY, MADE), run(PAY, MADE, OPEN), run(PAY, MADE, OPEN, { t: 'returned' }), run(PAY, no(503, 'order_unresolved', O))]) assert.deepEqual(C.next(s, { t: 'pay', key: 'pay_other001' }), s, s.step); });
test('after an end a new purchase starts clean', () => { for (const e of [got('failed'), got('expired'), got('cancelled'), got('paid')]) { const s = C.next(run(PAY, MADE, OPEN, e), { t: 'pay', key: 'pay_other001' }); assert.deepEqual([s.step, s.key, s.orderId, s.payUrl, s.order], ['starting', 'pay_other001', null, null, null]); } });
test('unresolved: look, never pay again', () => { const s = run(PAY, no(503, 'order_unresolved', O, 'Check My payments first.')); assert.equal(s.step, 'unsure'); assert.equal(s.orderId, O); const v = C.view(s); assert.ok(!v.buttons.includes('pay') && !v.buttons.includes('restart') && v.buttons.includes('check')); assert.equal(v.text, 'Check My payments first.'); });
test('the server’s note makes it unsure, and paid still ends it', () => { const s = run(PAY, MADE, OPEN, got('pending', { statusNote: 'We’re still confirming.', canRetry: false })); assert.equal(s.step, 'unsure'); assert.equal(C.next(s, got('paid')).step, 'paid'); });
test('another account: 404 says so, and nothing else does', () => { const s = run(PAY, MADE, OPEN, { t: 'orderFailed', fail: { status: 404 } }); assert.equal(s.step, 'notFound'); assert.match(C.view(s).text, /another account/); for (const st of [0, 401, 403, 429, 500]) assert.equal(C.next(run(PAY, MADE, OPEN), { t: 'orderFailed', fail: { status: st } }).step, 'paying'); });
test('a page that isn’t safe is never opened', () => {
  for (const u of ['http://pay.example', 'javascript:alert(1)', 'upi://pay?pa=x', 'https://a@evil.example', 'https://', ' https://x.example', 'https://x.example/\nq', 'https:\\\\x', 'data:text/html,x', '', null, 5, 'https://x/' + 'a'.repeat(2001)]) { assert.equal(C.payUrl(u), null, String(u).slice(0, 40)); assert.notEqual(run(PAY, { ...MADE, payUrl: u } as C.Event).step, 'ready'); }
  assert.equal(C.payUrl(URL1), URL1); assert.equal(C.payUrl('http://127.0.0.1:8000/sandbox/1', 'http://127.0.0.1:8000'), 'http://127.0.0.1:8000/sandbox/1'); assert.equal(C.payUrl('http://127.0.0.1:80001/x', 'http://127.0.0.1:8000'), null);
});
test('the return link gives an id and nothing else', () => {
  assert.equal(C.returnedOrder(`vibeloop://open/PaymentResult?orderId=${O}&status=paid&amount=1`), O);
  for (const u of ['vibeloop://open/PaymentResult', 'vibeloop://open/PostDetail?orderId=' + O, `https://x/PaymentResult?orderId=${O}`, 'vibeloop://open/PaymentResult?orderId=..%2F..%2Fme', 'vibeloop://open/PaymentResult?orderId=%', `vibeloop://open/PaymentResult?orderId=${O}&orderId=ord_x99`, `vibeloop://open/PaymentResult#?orderId=${O}`, `vibeloop://open/PaymentResultX?orderId=${O}`, null, 3]) assert.equal(C.returnedOrder(u), null, String(u));
});
test('no gateway is ever named, also when the server does', () => {
  for (const w of ['Razorpay refused', 'razor pay', 'CASHFREE down', 'Cash free', 'PayU said no', 'PayUmoney', 'Opens the sandbox checkout']) { assert.equal(C.words(w), null, w); const s = run(PAY, no(400, undefined, undefined, w)); assert.ok(!C.view(s).text.includes(w)); }
  assert.equal(C.words('Pay using UPI'), 'Pay using UPI'); assert.equal(C.words(' ok '), 'ok'); for (const x of ['', ' ', null, 4, 'a'.repeat(301)]) assert.equal(C.words(x), null);
  const texts = Object.values(readFileSync(new URL('../src/lib/checkout.ts', import.meta.url), 'utf8').match(/title: '[^']*'|text: t\('[^']*'|\?\? '[^']*'/g) ?? []); assert.ok(texts.length > 12); for (const x of texts) assert.doesNotMatch(x, /razor|cashfree|payu|sandbox/i);
});
test('"nothing was charged" is never claimed by the app', () => assert.doesNotMatch(readFileSync(new URL('../src/lib/checkout.ts', import.meta.url), 'utf8').replace(/^\/\/.*$/gm, ''), /nothing was charged|not charged|won.t be charged/i));
test('test mode is said on every step of an order that has it', () => { for (const s of [run(PAY, MADE), run(PAY, MADE, OPEN), run(PAY, MADE, OPEN, { t: 'returned' }), ...['paid', 'failed', 'expired', 'cancelled', 'refunded'].map(x => run(PAY, MADE, OPEN, got(x)))]) assert.match(C.view(s).text, /Test mode/, s.step); });
test('every step has a title, and only unfinished ones look busy', () => { const all: C.Step[] = ['idle', 'starting', 'ready', 'paying', 'confirming', 'paid', 'failed', 'expired', 'cancelled', 'refunded', 'unsure', 'notFound', 'refused', 'offline']; for (const step of all) { const v = C.view({ ...C.START, step }); assert.ok(v.title); assert.equal(v.busy, ['starting', 'paying', 'confirming'].includes(step), step); } });
test('reopening needs the server’s permission', () => { const s = run(PAY, MADE, OPEN, { t: 'returned' }, got('pending', { canRetry: false })); assert.ok(!C.view(s).buttons.includes('open')); assert.ok(C.view(run(PAY, MADE, OPEN, { t: 'returned' }, got('pending'))).buttons.includes('open')); assert.equal(C.next(s, { t: 'again', payUrl: 'http://x' }), s); assert.equal(C.next(s, { t: 'again', payUrl: URL1 }).step, 'ready'); });
test('looking: fast, slower, then stops; never without an order, never after the end', () => {
  let s = run(PAY, MADE, OPEN, { t: 'returned' }); const w: (number | null)[] = []; for (let i = 0; i <= C.MAX_POLLS; i++) { w.push(C.pollIn(s)); s = C.next(s, { t: 'polled' }); }
  assert.ok(w.slice(0, C.FAST_N).every(x => x === C.FAST_MS) && w.slice(C.FAST_N, C.MAX_POLLS).every(x => x === C.SLOW_MS) && w[C.MAX_POLLS] === null); const total = w.reduce<number>((a, b) => a + (b ?? 0), 0); assert.ok(total > 100_000 && total < 150_000, String(total));
  assert.equal(C.view(s).busy, false); assert.ok(C.view(s).buttons.includes('check')); assert.equal(C.pollIn(C.next(s, { t: 'again' })), C.FAST_MS);
  for (const x of [C.START, run(PAY), run(PAY, MADE), run(PAY, no(0)), run(PAY, MADE, OPEN, got('paid')), run(PAY, MADE, OPEN, got('failed'))]) assert.equal(C.pollIn(x), null, x.step);
});
test('what to ask: the gateway only when the person is back or taps', () => { const s = run(PAY, MADE, OPEN); assert.deepEqual(['timer', 'returned', 'button'].map(w => C.look(s, w as any)), ['read', 'check', 'check']); assert.equal(C.look(run(PAY, MADE, OPEN, got('paid')), 'button'), 'read'); assert.equal(C.look(run(PAY, MADE, OPEN, got('failed')), 'button'), 'check'); for (const x of [C.START, run(PAY)]) assert.equal(C.look(x, 'button'), null); });
test('rupees, from the one formatter', () => { for (const [p, t] of [[0, '₹0'], [100, '₹1'], [9950, '₹99.50'], [9905, '₹99.05'], [12345600, '₹1,23,456'], [1234567890, '₹1,23,45,678.90']] as [number, string][]) assert.equal(inr(p), t); assert.equal(inr(null), '—'); assert.match(C.view(run(PAY, MADE, OPEN, got('paid'))).text, /^₹99 for Backstage Pass/); });
test('keys fit the server’s rule, and weak randomness is refused', () => {
  for (const r of ['0123456789abcdef', 'a1b2-c3d4_e5f6.g7h8i9', 'q1w2e3r4t5'.repeat(50)]) { const k = C.newKey(() => r); assert.ok(k.length >= 20 && k.length <= 100 && /^pay_[A-Za-z0-9]+$/.test(k), k); }
  for (const r of ['', 'a', '0'.repeat(40), '---------------------', '123456789abcdef', 'ababababababababab']) assert.throws(() => C.newKey(() => r), /weak/, r);
});
const W: C.What = { kind: 'subscription', ref: 'plan_1', creatorId: 'u4', amount: 9900 }; const KK = 'pay_0123456789abcdef'; const ME = 'usr_1';
test('nothing is sent, and no answer counts, before the key is on the phone', () => {
  const s = C.next(C.START, { t: 'pay', key: KK }); assert.equal(C.canSend(s), false); assert.equal(C.next(s, MADE), s); assert.equal(C.next(s, no(500)), s); assert.equal(C.canSend(C.next(s, { t: 'kept', key: 'pay_other' })), false);
  const k = C.next(s, { t: 'kept', key: KK }); assert.equal(C.canSend(k), true); assert.equal(C.next(k, { t: 'keepFailed' }), k);
  const f = C.next(s, { t: 'keepFailed' }); assert.deepEqual([f.step, f.key, f.orderId], ['refused', null, null]); assert.match(C.view(f).text, /not started/);
});
test('the key outlives the sheet, the app and an account switch', () => {
  for (const lost of [no(0), no(500), no(502), no(503), no(429)]) {
    const s = C.next(C.next(C.next(C.START, { t: 'pay', key: KK }), { t: 'kept', key: KK }), lost); const rec = JSON.parse(JSON.stringify(C.keep(s, ME, W, 1000)));
    assert.equal(C.keep(C.next(s, { t: 'reset' }), ME, W, 2000), undefined);                          // closing the sheet removes nothing
    const back = C.resume(rec, ME, W, 5000); assert.equal(C.next(back, { t: 'pay', key: 'pay_fedcba9876543210' }).key, KK);
    assert.deepEqual(C.resume(rec, 'usr_2', W, 5000), C.START);
  }
});
test('killed right after the send: same key; after the order is known: no Pay, only looking', () => {
  const sent = run({ t: 'pay', key: KK }); assert.equal(C.next(C.resume(C.keep(sent, ME, W, 1), ME, W, 2), { t: 'pay', key: 'pay_fedcba9876543210' }).key, KK);
  const made = C.next(sent, MADE); const back = C.resume(C.keep(made, ME, W, 1), ME, W, 2); assert.deepEqual([back.step, back.orderId, back.key], ['confirming', O, KK]);
  assert.equal(C.next(back, { t: 'pay', key: 'pay_fedcba9876543210' }), back); assert.equal(C.next(back, got('paid')).step, 'paid'); assert.equal(C.pollIn(back), C.FAST_MS);
});
test('the record is removed only by an end or the server’s own code', () => {
  const at = (...e: C.Event[]) => C.keep(run({ t: 'pay', key: KK }, ...e), ME, W, 1);
  for (const x of ['paid', 'refunded', 'failed', 'expired', 'cancelled']) assert.equal(at(MADE, OPEN, got(x)), null, x);
  for (const c of ['refused', 'order_closed', 'key_reused']) assert.equal(at(no(409, c, O)), null, c);
  for (const e of [[], [MADE], [MADE, OPEN], [MADE, OPEN, { t: 'returned' }], [MADE, OPEN, got('pending')], [MADE, OPEN, { t: 'orderFailed', fail: { status: 404 } }], [no(0)], [no(400)], [no(429)], [no(502)], [no(503, 'order_unresolved', O)]] as C.Event[][]) assert.equal((at(...e) as C.Kept).key, KK, JSON.stringify(e));
});
test('another purchase, a damaged or an old record starts clean', () => {
  const rec = C.keep(run({ t: 'pay', key: KK }), ME, W, 1000) as C.Kept;
  for (const w of [{ ...W, ref: 'plan_2' }, { ...W, kind: 'product' }, { ...W, creatorId: 'u5' }, { ...W, note: 'x' }, { ...W, currency: 'USD' }]) assert.equal(C.resume(rec, ME, w, 2000), C.START);
  assert.equal(C.resume(rec, ME, { ...W, amount: 1 }, 2000).key, KK);                                  // a price change is still the same purchase, as on the server
  const tip = { ...W, kind: 'tip' }, t1 = C.keep(run({ t: 'pay', key: KK }), ME, tip, 1000); assert.equal(C.resume(t1, ME, { ...tip, amount: 1 }, 2000), C.START); assert.equal(C.resume(t1, ME, tip, 2000).key, KK);
  for (const bad of [null, 1, 'x', {}, { ...rec, v: 2 }, { ...rec, key: 'pay_' }, { ...rec, key: 5 }, { ...rec, at: 'x' }, { ...rec, what: '' }]) assert.equal(C.resume(bad, ME, W, 2000), C.START); assert.equal(C.resume(rec, '', W, 2000), C.START); assert.equal(C.resume({ ...rec, account: '' }, '', W, 2000), C.START); assert.equal(C.resume(rec, ME, W, 1001 + C.KEEP_MS), C.START);
  assert.equal(C.resume({ ...rec, orderId: '../me' }, ME, W, 2000).orderId, null);
});
test('one wrong 404 can’t lead to a second payment', () => { const s = run(PAY, MADE, OPEN, { t: 'orderFailed', fail: { status: 404 } }); assert.equal(s.orderId, O); assert.equal(C.next(s, { t: 'pay', key: 'pay_other001' }), s); assert.deepEqual(C.view(s).buttons, ['check', 'close']); assert.deepEqual(['timer', 'returned', 'button'].map(w => C.look(s, w as any)), [null, null, 'check']); assert.equal(C.pollIn(s), null); assert.equal(C.next(s, got('paid')).step, 'paid'); });
test('after an ordinary no the cart may change: the same key is sent, and the server decides', () => { const s = run(PAY, no(400, undefined, undefined, 'Pick an amount')); assert.equal(C.next(s, { t: 'pay', key: 'pay_other001' }).key, K); assert.equal(C.next(run(PAY, no(409, 'key_reused', O)), { t: 'pay', key: 'pay_other001' }).key, 'pay_other001'); });
test('random orders of events never end badly', () => {
  let seed = 7; const rnd = (n: number) => (seed = (seed * 1103515245 + 12345) % 2147483648) % n;
  const evs: C.Event[] = [PAY, { t: 'kept', key: K }, { t: 'kept', key: K }, { t: 'keepFailed' }, { t: 'pay', key: 'pay_other001' }, MADE, { t: 'created' }, no(0), no(502), no(503, 'order_unresolved', O), OPEN, { t: 'openFailed' }, { t: 'returned' }, { t: 'polled' }, { t: 'again' }, { t: 'again', payUrl: URL1 }, got('pending'), got('failed'), got('paid'), { t: 'orderFailed', fail: { status: 404 } }];
  for (let i = 0; i < 4000; i++) { let s = C.START; for (let j = 0; j < 25; j++) { const e = evs[rnd(evs.length)], was = s; s = C.next(s, e); if (s.step === 'paid' && was.step !== 'paid') assert.ok(e.t === 'order' && (e.order as any).status === 'paid'); if (was.step === 'paid') assert.ok(s.step === 'paid' || s.step === 'starting', s.step); if (s.payUrl) assert.equal(C.payUrl(s.payUrl), s.payUrl); if (s.step === 'ready') assert.ok(s.payUrl && s.orderId); C.view(s); } }
});
test('readOrder keeps only known statuses and clean words', () => { assert.equal(C.readOrder(ord('weird'), O)?.status, 'pending'); assert.equal(C.readOrder(ord('paid', { statusNote: 'Razorpay is slow' }), O)?.statusNote, null); assert.equal(C.readOrder(ord('pending', { label: 'PayU item' }), O)?.label, 'Payment'); assert.equal(C.readOrder(ord('paid'), 'ord_else1'), null); });

const LEFT: C.Event[] = [PAY, MADE, OPEN, { t: 'returned' }]; const pend = (via: 'read' | 'check', more: object = {}): C.Event => ({ t: 'order', order: ord('pending', { canRetry: false, ...more }), via });
test('a payment page the person left: after a check they may start again, with a warning and a new key', () => {
  const s = run(...LEFT, pend('check')); const v = C.view(s); assert.deepEqual(v.buttons, ['check', 'startAgain', 'close']); assert.match(v.text, /If you paid, don’t start again/); assert.match(v.text, /Test mode/); assert.equal(v.busy, false); assert.equal(C.pollIn(s), null);
  const n = C.next(s, { t: 'startAgain', key: KK }); assert.deepEqual([n.step, n.key, n.orderId, n.kept, n.stale, n.order], ['starting', KK, null, false, false, null]); assert.equal(C.canSend(n), false);
  assert.equal((C.keep(n, ME, W, 1) as C.Kept).key, KK); assert.equal((C.keep(s, ME, W, 1) as C.Kept).key, K);      // the old record stays until the new one is written
  assert.equal(C.next(s, { t: 'pay', key: KK }), s);                                                                 // Pay alone never does it
});
test('start again is offered only then', () => {
  const never = [run(...LEFT), run(...LEFT, pend('read')), run(...LEFT, pend('check', { canRetry: true })), run(...LEFT, pend('check', { statusNote: 'We’re still confirming.' })), run(PAY, MADE), run(PAY, no(503, 'order_unresolved', O)), run(PAY, MADE, OPEN, { t: 'orderFailed', fail: { status: 404 } }), C.START,
    ...['paid', 'refunded', 'failed', 'expired', 'cancelled'].map(x => run(...LEFT, pend('check'), got(x)))];
  for (const s of never) { assert.ok(!C.view(s).buttons.includes('startAgain'), s.step); assert.deepEqual(C.next(s, { t: 'startAgain', key: KK }), s, s.step); }
  const w = run(...LEFT, pend('check')); assert.equal(C.next(w, pend('read')).stale, true); assert.equal(C.next(w, pend('read', { statusNote: 'We’re still confirming.' })).stale, false); assert.equal(C.next(w, pend('read', { canRetry: true })).stale, false);
  assert.equal(C.next(w, got('paid')).step, 'paid'); assert.equal(C.next(w, { t: 'orderFailed', fail: { status: 404 } }).step, 'notFound'); assert.equal(C.next(C.next(w, { t: 'orderFailed', fail: { status: 404 } }), { t: 'startAgain', key: KK }).step, 'notFound');
});
test('also after the app was closed', () => { const back = C.resume(C.keep(run(...LEFT), ME, W, 1), ME, W, 2); assert.equal(C.look(back, 'button'), 'check'); assert.equal(C.next(C.next(back, pend('check')), { t: 'startAgain', key: 'pay_fedcba9876543210' }).key, 'pay_fedcba9876543210'); });
