// Payments on the business website in a real browser: every state of a payment in the server's words, LoopVib's own UPI ID, receipts, and a file that can't be made. The API is stubbed: nothing is paid.
// Usage: node web/test/payments.e2e.mjs <preview base>/ads   (needs playwright; CHROME=1: the Chrome of this computer)
import { chromium } from 'playwright';
const base = (process.argv[2] || 'http://127.0.0.1:5180/ads').replace(/\/$/, ''); let fail = 0, passed = 0;
const ok = (c, m) => { if (c) passed++; else { fail++; console.log('FAIL', m); } };
const b = await chromium.launch(process.env.CHROME ? { channel: 'chrome' } : {}), T0 = Date.UTC(2026, 11, 20, 6);
const order = (phase, more = {}) => ({ id: 'ord_1', kind: 'ad_topup', at: T0, word: `Word ${phase}`, label: 'Ad wallet', status: 'created', amount: 123450, canRetry: false, phase, title: `Title ${phase}`, say: `Sentence ${phase}`, ...more });
const upi = utr => ({ intent: 'upi://pay?pa=test@bank&pn=LoopVib%20Test&am=1234.50&cu=INR&tn=ord_1', upiId: 'test@bank', payee: 'LoopVib Test', amount: 123450, utr });
const topup = { kind: 'topup', amount: 123450, campaignId: null, orderId: 'ord_1', note: '', at: T0 };

/** One tab with its own answers. s: { order, wallet: [...], plan, orders, papers, get: { path: () => [status, body] } } */
async function tab(s) {
  const p = await b.newPage(); p.setDefaultTimeout(8000); p.asked = [];
  p.on('pageerror', e => { fail++; console.log('PAGE ERROR', String(e).slice(0, 300)); });
  await p.addInitScript(() => sessionStorage.setItem('vibeloop.adworks.token', 'demo-token'));
  await p.route(/:8787\//, r => {
    const q = r.request(), u = new URL(q.url()), at = u.pathname, j = (x, status = 200) => r.fulfill({ status, contentType: 'application/json', body: JSON.stringify(x) }); p.asked.push(`${q.method()} ${at}${u.search}`);
    const own = s.get?.[at]; if (own) { const [status, body] = own(q); return typeof body === 'string' ? r.fulfill({ status, contentType: 'application/pdf', body }) : j(body, status); }
    if (at === '/me') return j({ handle: '@d', name: 'D' });
    if (at === '/app-config') return j({ features: { invoicePdf: s.papers !== false, adsManagerPlan: !!s.plan }, pay: { shown: ['ad_topup', 'subscription'] } });
    if (at === '/business/account') return j({ id: 'a', businessName: 'Demo', status: 'verified', wallet: 500000, at: 0, walletHistory: s.wallet ?? [], policy: { minBudget: 100, minTopup: 50000, cpmRate: 1, placements: ['feed'] } });
    if (at === '/business/billing') return j({ spendable: 500000, recharge: { on: false, below: 0, amount: 0 }, gstOn: true });
    if (at === '/business/ads-plan') return j(s.plan);
    if (at === '/me/orders') return j({ orders: s.orders ?? [] });
    if (at === '/me/leads/purchases') return j({ detail: 'Not found' }, 404);      // lead billing is off
    if (at === '/me/orders/ord_1' || at === '/me/orders/ord_1/check') return s.order ? j(s.order) : j({ detail: 'Not found' }, 404);
    return j([]);
  });
  return p;
}
const show = async s => { const p = await tab(s); await p.goto(`${base}/#/billing/result?order=ord_1`); await p.locator('[data-mscreen=PaymentResult] h1').waitFor(); await p.waitForTimeout(250); return p; };
const buttons = p => p.locator('[data-mscreen=PaymentResult] button').allInnerTexts();
const ALL = ['Check again', 'Open payment again', 'Try again', 'Receipt (PDF)', 'Refresh wallet', 'Send UTR', 'Cancel this payment'];

// 1. every state: its own words, and only the buttons that make sense in it
const STATES = [
  ['unpaid, at a gateway', { order: order('unpaid', { canRetry: true, canCancel: true }) }, 'Title unpaid', ['Check again', 'Open payment again', 'Cancel this payment']],
  ['unpaid, to our own UPI ID', { order: order('unpaid', { direct: upi(null), canCancel: true }) }, 'Title unpaid', ['Send UTR', 'Cancel this payment']],
  ['waiting for the bank', { order: order('checking') }, 'Title checking', ['Check again']],
  ['our team checks the UTR', { order: order('utr', { direct: { utr: 'waiting' } }) }, 'Title utr', ['Check again']],
  ['the UTR was not found', { order: order('utr_refused', { direct: upi('refused'), canCancel: true }) }, 'Title utr_refused', ['Check again', 'Send UTR', 'Cancel this payment']],
  ['the page has closed', { order: order('late', { canCancel: true }) }, 'Title late', ['Check again', 'Try again', 'Cancel this payment']],
  ['no clear answer', { order: order('unsure') }, 'Title unsure', ['Check again']],
  ['failed', { order: order('failed', { status: 'failed' }) }, 'Title failed', ['Try again']],
  ['expired', { order: order('expired', { status: 'expired' }) }, 'Title expired', ['Try again']],
  ['cancelled', { order: order('cancelled', { status: 'cancelled' }) }, 'Title cancelled', ['Try again']],
  ['paid, the wallet not yet', { order: order('paid', { status: 'paid' }) }, 'Payment confirmed', ['Refresh wallet', 'Receipt (PDF)']],
  ['paid, in the wallet', { order: order('paid', { status: 'paid' }), wallet: [topup] }, 'Payment confirmed', ['Receipt (PDF)']],
  ['paid, no papers', { order: order('paid', { status: 'paid' }), wallet: [topup], papers: false }, 'Payment confirmed', []],
  ['a part given back', { order: order('part_back', { status: 'partially_refunded', back: { done: 10000, coming: 5000 } }), wallet: [topup] }, 'Title part_back', ['Receipt (PDF)']],
  ['given back', { order: order('back', { status: 'refunded' }), wallet: [topup] }, 'Title back', ['Receipt (PDF)']],
  ['this sign-in cannot read the order', { order: null }, 'Waiting for the bank', ['Check again']],
];
for (const [name, s, title, want] of STATES) {
  const p = await show(s), h = await p.locator('[data-mscreen=PaymentResult] h1').innerText(), have = await buttons(p), text = await p.locator('[data-mscreen=PaymentResult]').innerText();
  ok(h === title, `${name}: heading "${h}", expected "${title}"`);
  for (const x of ALL) ok(have.includes(x) === want.includes(x), `${name}: button "${x}" ${want.includes(x) ? 'is missing' : 'should not be here'}`);
  if (s.order && title.startsWith('Title')) ok(text.includes(`Sentence ${s.order.phase}`), `${name}: the server's sentence`);
  if (!/^(paid|a part|given)/.test(name)) ok(!/confirmed|was added|successful/i.test(text), `${name}: says nothing of success`);
  if (name === 'a part given back') ok(text.includes('₹50 is on its way back to you.'), 'what is on its way back is told');
  if (name === 'paid, in the wallet') ok(text.includes('₹1,234.50 was added to your ad wallet.'), 'the wallet has it');
  await p.close();
}

// 2. our own UPI ID: a code to scan, 12 digits, sent once; "paid" is never said by the page itself
{
  const s = { order: order('unpaid', { direct: upi(null) }), get: {} }; let sent = null;
  s.get['/me/orders/ord_1/utr'] = q => { sent = q.postDataJSON(); s.order = order('utr', { direct: { utr: 'waiting' } }); return [200, { ok: true }]; };
  const p = await show(s); ok(await p.getByRole('img', { name: 'UPI code to pay ₹1,234.50' }).isVisible(), 'the UPI code is drawn');
  const send = p.getByRole('button', { name: 'Send UTR' }), box = p.getByLabel(/UTR/); await box.fill('12345'); ok(await send.isDisabled(), 'five digits are not enough');
  await box.fill('1234 5678 9012'); ok(await box.inputValue() === '123456789012' && await send.isEnabled(), 'only digits, twelve of them'); await send.click();
  await p.getByRole('heading', { name: 'Title utr' }).waitFor(); ok(sent?.utr === '123456789012' && !await p.locator('[data-mscreen=UpiPay]').count(), 'sent once, then the page waits for our team'); await p.close();
}

// 2b. several UPI IDs of ours: one can be chosen before the money is sent, never after a number was sent
{
  const two = utr => ({ ...upi(utr), accounts: [{ id: 'u1', upiId: 'test@bank', name: 'One' }, { id: 'u2', upiId: 'other@bank', name: 'Two' }] }); let to = null;
  const p = await show({ order: order('unpaid', { direct: two(null) }), get: { '/me/orders/ord_1/upi-account': q => { to = q.postDataJSON(); return [200, { ...upi(null), upiId: 'other@bank' }]; } } });
  await p.getByLabel('Pay to').selectOption('u2'); await p.locator('[data-mscreen=UpiPay] code', { hasText: 'other@bank' }).waitFor(); ok(to?.id === 'u2', 'the other UPI ID is asked for'); await p.close();
  const q = await show({ order: order('utr_refused', { direct: two('refused') }) }); await q.getByRole('button', { name: 'I haven’t paid yet' }).click(); await q.getByRole('img', { name: /UPI code/ }).waitFor(); ok(!await q.getByLabel('Pay to').count(), 'no choice after a number was sent'); await q.close();
}

// 2c. a payment that was begun and not paid can be cancelled: asked once more, then the page says so and nothing can be paid
{
  const s = { order: order('unpaid', { direct: upi(null), canCancel: true }), get: {} }; let n = 0;
  s.get['/me/orders/ord_1/cancel'] = () => { n++; s.order = order('cancelled', { status: 'cancelled' }); return [200, { ok: true, status: 'voided' }]; };
  const p = await show(s); await p.getByRole('button', { name: 'Cancel this payment' }).click(); const box = p.getByRole('group', { name: 'Cancel this payment' }); await box.waitFor(); ok(n === 0 && /Have you paid already\?/.test(await box.innerText()), 'one tap cancels nothing: it asks whether money was sent');
  await box.getByRole('button', { name: 'Keep it' }).click(); ok(n === 0 && await p.getByRole('button', { name: 'Send UTR' }).isVisible(), 'kept'); await p.getByRole('button', { name: 'Cancel this payment' }).click(); await p.getByRole('button', { name: 'I haven’t paid, cancel it' }).click();
  await p.getByRole('heading', { name: 'Title cancelled' }).waitFor(); ok(n === 1 && !await p.locator('[data-mscreen=UpiPay]').count() && !(await buttons(p)).includes('Cancel this payment'), 'cancelled once, and the code is gone'); await p.close();
}

// 3. a receipt that can't be made says so and can be tried again; then it is saved under a readable name
{
  let n = 0; const p = await show({ order: order('paid', { status: 'paid' }), wallet: [topup], get: { '/business/billing/receipts/ord_1/pdf': () => ++n === 1 ? [500, { detail: 'Traceback: boom' }] : [200, '%PDF-1.4 test'] } });
  await p.getByRole('button', { name: 'Receipt (PDF)' }).click(); const err = p.getByRole('alert').filter({ hasText: 'could not make this file' }); await err.waitFor();
  ok(!/Traceback|500/.test(await err.innerText()), 'no machine words'); const file = p.waitForEvent('download'); await err.getByRole('button', { name: 'Try again' }).click();
  ok((await file).suggestedFilename() === 'loopvib-receipt-ord_1.pdf', 'the file has a readable name'); await p.waitForTimeout(150); ok(await err.count() === 0, 'the message goes away'); await p.close();
}

// 4. billing: a receipt beside every top-up, a statement of the month in three formats
{
  const p = await tab({ wallet: [topup, { ...topup, kind: 'spend', amount: -2000, orderId: null }] }); await p.goto(`${base}/#/billing`); await p.locator('[data-mscreen=WalletStatement]').waitFor();
  ok(await p.getByRole('button', { name: 'Receipt', exact: true }).count() === 1, 'one top-up, one receipt'); const got = p.waitForEvent('download'); await p.getByRole('button', { name: 'Excel' }).click();
  ok(/^ad-wallet-\d{4}-\d\d\.xlsx$/.test((await got).suggestedFilename()) && p.asked.some(x => /GET \/business\/billing\/statement\?month=\d{4}-\d\d&fmt=xlsx/.test(x)), 'the statement as Excel'); await p.close();
}

// 5. the plan page: a payment that waits is never offered again, what was paid has its receipt
{
  const plan = { on: true, open: false, why: '', until: null, owner: true, replaces: null, pausedAds: 0, plans: [{ id: 'pl', name: 'Ads', perks: [], period: 'month', price: { amount: 49900, display: '₹499' } }], waiting: { orderId: 'ord_1', payUrl: null, amount: 49900, phase: 'utr', title: 'Title utr', say: 'Sentence utr', canCancel: false } };
  const sub = (phase, id) => order(phase, { id, kind: 'subscription', label: 'Ads plan', amount: 49900 }), rows = [sub('paid', 'ord_7'), sub('back', 'ord_8'), sub('taken_back', 'ord_9'), sub('unpaid', 'ord_1')];
  const p = await tab({ plan, orders: rows, order: sub('utr', 'ord_1') }); await p.goto(`${base}/#/plan`); await p.getByRole('heading', { name: 'Title utr' }).waitFor(); await p.locator('[data-mscreen=PlanPayments]').waitFor();
  ok(!await p.getByRole('button', { name: /^Pay ₹/ }).count() && !await p.getByText('Want another plan?').count(), 'the plan is not offered a second time'); ok(await p.locator('[data-mscreen=PlanPayments] tbody tr').count() === 3, 'money that came is listed, a payment that did not is not');
  ok(await p.locator('[data-mscreen=PlanPayments]').getByRole('button', { name: 'Receipt' }).count() === 2, 'a receipt for what is paid or given back, none when the bank took it');
  await p.getByRole('button', { name: 'Open this payment' }).click(); await p.locator('[data-mscreen=PaymentResult]').waitFor(); ok(p.url().endsWith('#/billing/result?order=ord_1'), 'it leads to the payment'); await p.close();
  const began = await tab({ plan: { ...plan, waiting: { ...plan.waiting, payUrl: 'https://pay.test/x', phase: 'unpaid', canCancel: true } }, orders: rows, order: sub('unpaid', 'ord_1') }); await began.goto(`${base}/#/plan`); await began.getByText('Want another plan? Open this payment and cancel it first.').waitFor();
  await began.getByRole('button', { name: 'See this payment' }).click(); await began.locator('[data-mscreen=PaymentResult]').waitFor(); ok(began.url().endsWith('order=ord_1'), 'a payment with its own page can be seen, and cancelled there'); await began.close();
  const free = await tab({ plan: { ...plan, waiting: null }, orders: [], get: { '/money/subscribe': () => [200, { orderId: 'ord_1', payUrl: null }] }, order: sub('unpaid', 'ord_1') }); await free.goto(`${base}/#/plan`);
  await free.getByRole('button', { name: 'Pay ₹499' }).click(); await free.locator('[data-mscreen=PaymentResult]').waitFor(); ok(true, 'a plan paid to our own UPI ID opens the payment'); await free.close();
  // more people on the plan (planSeatSteps): the price comes from the server, and the same call pays
  const moreSeats = { included: 1, most: 20, kind: 'graduated', steps: [{ from: 1, to: 5, price: { amount: 5000, display: '₹50' } }, { from: 6, to: 20, price: { amount: 4000, display: '₹40' } }] }; let sent = null;
  const team = await tab({ plan: { ...plan, waiting: null, plans: [{ ...plan.plans[0], moreSeats }] }, orders: [], order: sub('unpaid', 'ord_1'), get: { '/money/plans/pl/seats': q => { const n = Number(new URL(q.url()).searchParams.get('extra')); return [200, { extra: n, people: 1 + n, amount: 49900 + n * 5000, display: `₹${499 + n * 50}`, seats: { amount: n * 5000, display: `₹${n * 50}` } }]; }, '/money/subscribe': q => { sent = q.postDataJSON(); return [200, { orderId: 'ord_1', payUrl: null }]; } } });
  await team.setViewportSize({ width: 390, height: 844 }); await team.goto(`${base}/#/plan`); await team.getByRole('button', { name: 'Add more people' }).click(); await team.getByText('Person 1 to 5: ₹50 for each').waitFor(); ok(await team.getByRole('button', { name: 'Pay ₹499' }).count() === 1, 'without a number the plan is bought as before');
  await team.getByLabel('How many more people, up to 20').fill('3'); await team.getByRole('button', { name: 'Pay ₹649' }).waitFor(); ok(!await team.getByRole('button', { name: 'Pay ₹499' }).count(), 'one button to pay, never two'); ok(await team.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'nothing is wider than a phone');
  if (process.env.SHOT) await team.screenshot({ path: process.env.SHOT, fullPage: true });
  await team.getByRole('button', { name: 'Pay ₹649' }).click(); await team.locator('[data-mscreen=PaymentResult]').waitFor(); ok(JSON.stringify(sent) === JSON.stringify({ planId: 'pl', seats: 3, amount: 64900 }), 'the number and the price that was shown are sent'); await team.close();
  const alone = await tab({ plan: { ...plan, waiting: null }, orders: [], order: sub('unpaid', 'ord_1') }); await alone.goto(`${base}/#/plan`); await alone.getByRole('button', { name: 'Pay ₹499' }).waitFor(); ok(!await alone.getByRole('button', { name: 'Add more people' }).count(), 'switched off: nothing new on the page'); await alone.close();
}
await b.close(); console.log(`${passed} checks passed, ${fail} failed`); process.exit(fail ? 1 : 0);
