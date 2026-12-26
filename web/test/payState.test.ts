import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { hasReceipt, phaseOf, planRows, startsAgain, stillOpen, upiToPay, words, type Seen } from '../src/payState.ts';
import { whyNoFile } from '../src/fileSay.ts';
const read = (f: string) => readFileSync(new URL(f, import.meta.url), 'utf8');
const rs = (p: number) => `₹${p / 100}`;
const o = (x: Partial<Seen>): Seen => ({ id: 'or_1', kind: 'ad_topup', status: 'pending', amount: 50000, ...x });
const OPEN = ['unpaid', 'checking', 'utr', 'utr_refused', 'late', 'unsure'], AGAIN = ['late', 'failed', 'expired', 'cancelled', 'owed'], PAID = ['paid', 'part_back', 'back', 'taken_back'];

test('every phase of the server is known: it waits, starts again, or is over', () => {
  const py = read('../../backend/app/pay_words.py'), all = [...py.slice(py.indexOf('WORDS:'), py.indexOf('\nOVER')).matchAll(/^ {4}"(\w+)": \(/gm)].map(m => m[1]); assert.equal(all.length, 14);
  assert.deepEqual([...new Set([...OPEN, ...AGAIN, ...PAID])].sort(), [...all].sort());
  for (const phase of all) { const x = o({ phase, title: 'T', say: 'S' }); assert.equal(stillOpen(x, false), OPEN.includes(phase), phase); assert.equal(startsAgain(x), AGAIN.includes(phase), phase); assert.equal(stillOpen(x, true), false, phase); }
});
test('"confirmed" is said only of a payment the server marked paid, or of money that is in the wallet', () => {
  for (const phase of [...OPEN, ...AGAIN, 'back', 'part_back', 'taken_back']) assert.doesNotMatch(Object.values(words(o({ phase, title: 'The heading', say: 'The sentence.' }), null, rs)).join(' '), /confirmed|success/i, phase);
  for (const status of ['pending', 'failed', 'expired', 'cancelled', 'refunded', 'something new']) assert.doesNotMatch(words(o({ status }), null, rs).title, /confirmed|success/i, status);
  assert.equal(words(null, null, rs).title, 'Waiting for the bank'); assert.equal(words(null, 50000, rs).title, 'Payment confirmed'); assert.match(words(o({ status: 'paid', phase: 'paid' }), null, rs).say, /₹500 is confirmed/);
  assert.match(words(o({ status: 'paid', phase: 'paid', kind: 'subscription', label: 'Ads plan' }), null, rs).say, /₹500 for Ads plan/);
  assert.equal(words(o({ status: 'paid', phase: 'paid', kind: 'service', credits: true, title: 'Payment successful', say: 'Paid with your service credits.' }), null, rs).say, 'Paid with your service credits.');
});
test('money given back is told, also when it had reached the wallet first', () => {
  for (const phase of ['back', 'part_back', 'taken_back']) assert.deepEqual(words(o({ phase, title: 'Given back', say: 'It was given back.' }), 50000, rs), { title: 'Given back', say: 'It was given back.' });
});
test('a server from before phases still gets the right words', () => {
  assert.equal(phaseOf(o({ canRetry: true })), 'unpaid'); assert.equal(phaseOf(o({})), 'checking'); assert.equal(phaseOf(o({ status: 'refunded' })), 'back'); assert.equal(words(o({ status: 'failed' }), null, rs).title, 'Payment failed'); assert.equal(phaseOf(null), 'checking');
});
test('the UPI code and the number form are there while our own UPI ID waits for money, and never while the number is being checked', () => {
  const direct = { intent: 'upi://pay?x', upiId: 'x', payee: 'y' };
  assert.equal(upiToPay(o({ phase: 'unpaid', direct })), true); assert.equal(upiToPay(o({ phase: 'utr_refused', direct })), true); for (const phase of ['utr', 'paid', 'cancelled', 'back', 'checking']) assert.equal(upiToPay(o({ phase, direct })), false, phase);
  assert.equal(upiToPay(o({ phase: 'unpaid' })), false); assert.equal(upiToPay(null), false);
});
test('a file that did not come says why, and never shows a fault of ours as a number', () => {
  assert.equal(whyNoFile(404, 'This file is not ready yet.'), 'This file is not ready yet.'); assert.equal(whyNoFile(409, { message: 'Nothing in this month.' }), 'Nothing in this month.'); assert.equal(whyNoFile(404, undefined), 'This file is not open for you now.');
  for (const s of [500, 502, 503]) assert.equal(whyNoFile(s, 'KeyError: x'), 'LoopVib could not make this file just now. Try again.'); assert.match(whyNoFile(429, 'x'), /Wait a minute/);
});
test('the plan page lists what was paid for plans, with a receipt while money was really received', () => {
  const all = ['unpaid', 'failed', 'expired', 'paid', 'part_back', 'back', 'taken_back'].map((phase, i) => o({ id: `or_${i}`, kind: 'subscription', phase })); const seen = planRows([o({ phase: 'paid', kind: 'tip' }), ...all]);
  assert.deepEqual(seen.map(x => x.phase), ['paid', 'part_back', 'back', 'taken_back']); assert.deepEqual(seen.map(hasReceipt), [true, true, true, false]);
});
test('every payment paper is a SaveFile: the reason and Try again stay beside the button', () => {
  const src = readdirSync(new URL('../src/', import.meta.url)).filter(f => f.endsWith('.tsx')).map(f => [f, read(`../src/${f}`)] as const);
  for (const [f, s] of src) for (const m of s.matchAll(/\bdownload\(\s*[`'"]([^`'"]*)/g)) assert.ok(!/billing|invoices|receipt/.test(m[1]), `${f}: ${m[1]} must go through <SaveFile>`);
  const p = read('../src/payments.tsx'); assert.ok(/a\.err && [^]{0,160}role="alert"[^]{0,160}Try again<\/button>/.test(p));
  const pages = read('../src/pages.tsx'); for (const x of [/<SaveFile [^>]*business\/invoices\//, /<SaveFile [^>]*billing\/receipts\//, /<WalletStatement/]) assert.ok(x.test(pages), String(x));
  assert.match(read('../src/company.tsx'), /<SaveFile [^>]*billing\/receipts\//); assert.equal(read('../src/adsPlan.tsx').match(/<PlanPayments \/>/g)?.length, 2);      // a company's payment, and both faces of the plan page
});
