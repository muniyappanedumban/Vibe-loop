import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { askedAmount, askedSay, lineSay, lineWord, paySay, payShort, payTitle, phaseOf, startsAgain, stillOpen, wasPaid, wentWrong, type Phase } from '../src/lib/paySay.ts';
const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
const t = (_: string, en: string) => en, rs = (p: number) => `₹${p / 100}`;
const ALL: Phase[] = ['unpaid', 'checking', 'utr', 'utr_refused', 'late', 'unsure', 'paid', 'part_back', 'back', 'failed', 'expired', 'cancelled', 'owed', 'taken_back'];

test('every phase has a heading, a short word and a sentence, with no gap left in it', () => {
  const seen = new Set<string>();
  for (const phase of ALL) {
    const o = { id: 'or_7', amount: 49900, phase, back: { done: 9900, coming: 0 } }, all = [payTitle(phase, t), payShort(phase, t), paySay(o, t, rs)];
    for (const s of all) assert.ok(s && !/[{}]|undefined|null/.test(s), `${phase}: ${s}`); seen.add(all[2]);
    assert.equal(/success/i.test(all.join(' ')), phase === 'paid', `${phase}: only a paid payment is a success`);
  }
  assert.equal(seen.size, ALL.length, 'two phases with the same sentence');
});
test('a payment waits, was paid, or can be started again: never two at once, except the page whose time is over', () => {
  for (const p of ALL) { assert.notEqual(stillOpen(p), wasPaid(p) || (startsAgain(p) && p !== 'late'), p); if (startsAgain(p)) assert.equal(wasPaid(p), false, p); if (wentWrong(p)) assert.equal(wasPaid(p), false, p); }
  assert.ok(stillOpen('late') && startsAgain('late'), 'late: ask once more, or start again');
});
test('while the bank has not answered, nobody is told to pay again', () => {
  for (const p of ['checking', 'utr'] as const) { assert.match(paySay({ id: 'x', amount: 1, phase: p }, t, rs), /Don't pay again/, p); assert.equal(startsAgain(p), false, p); }
  assert.doesNotMatch(paySay({ id: 'x', amount: 1, phase: 'unsure' }, t, rs), /pay again|start again/i);
});
test('money given back: how much, and the number to write to us with where it can be needed', () => {
  assert.match(paySay({ id: 'or_7', amount: 49900, phase: 'part_back', back: { done: 9900, coming: 0 } }, t, rs), /^₹99 of your ₹499 was given back/); assert.match(paySay({ id: 'or_7', amount: 49900, phase: 'back' }, t, rs), /^₹499 was given back/);
  for (const p of ['failed', 'expired', 'cancelled', 'unsure', 'utr_refused', 'taken_back', 'late'] as const) assert.match(paySay({ id: 'or_7', amount: 1, phase: p }, t, rs), /or_7/, p);
});
test('paid with service credits: no bank is in it, and what comes back is credits again', () => {
  const o = (phase: Phase) => paySay({ id: 'or_7', amount: 7300, phase, credits: true, back: { done: 1100, coming: 0 } }, t, rs);
  assert.equal(o('paid'), 'Paid with your service credits.'); assert.equal(o('part_back'), '₹11 of your ₹73 was given back to you as service credits.'); assert.equal(o('back'), '₹73 was given back to you as service credits.'); assert.match(o('failed'), /or_7/);
  assert.doesNotMatch(['paid', 'part_back', 'back'].map(p => o(p as Phase)).join(' '), /bank/i); assert.equal(askedSay({ status: 'refunded', credits: true }, t), 'It is back on your account as service credits.'); assert.match(askedSay({ status: 'refunded', credits: false }, t), /working days/);
});
test('a server from before phases: worked out from its status, never better than it said', () => {
  assert.equal(phaseOf({ status: 'pending', canRetry: true }), 'unpaid'); assert.equal(phaseOf({ status: 'pending', canRetry: false }), 'checking'); assert.equal(phaseOf({ status: 'pending', statusNote: 'We could not confirm it' }), 'unsure');
  assert.equal(phaseOf({ status: 'paid' }), 'paid'); assert.equal(phaseOf({ status: 'refunded' }), 'back'); for (const s of ['', 'new word', undefined]) assert.equal(phaseOf({ status: s }), 'unsure'); assert.equal(phaseOf({ status: 'paid', phase: 'word of a newer server' }), 'paid');
});
test('a line of Transactions: a refund that failed is not called "not paid", and an older server keeps the page\'s own words', () => {
  const line = (phase?: string | null) => ({ id: 'or_7', state: 'pending', amount: 100, phase });
  assert.equal(lineWord(line('refund_failed'), t), 'Not sent back yet'); assert.equal(lineWord(line('refund_coming'), t), 'On its way back to you'); assert.equal(lineWord(line('utr'), t), 'Checking your UTR'); assert.equal(lineWord(line(null), t), null); assert.equal(lineWord(line('?'), t), null);
  assert.match(lineSay(line('refund_failed'), t, rs)!, /You need to do nothing/); assert.equal(lineSay(line('paid'), t, rs), null); assert.equal(lineSay({ ...line('failed'), amount: null }, t, rs), null);
  // given back in full: the payment and the money that came back are two lines, with two words; without a line of its own (staff wrote it down) the payment says it
  assert.equal(lineWord({ ...line('back'), state: 'paid' }, t), 'Paid, then given back'); assert.equal(lineWord(line('refund_sent'), t), 'Money given back'); assert.equal(lineWord({ ...line('back'), state: 'refunded' }, t), 'Money given back');
});
test('another UPI ID of ours can be chosen only while no number was sent: the server keeps the one the money went to', () => {
  assert.match(src('components/DirectPay.tsx'), /accounts\?\.length \?\? 0\) > 1 && !given\.utr \?/); assert.match(readFileSync(new URL('../../web/src/payments.tsx', import.meta.url), 'utf8'), /accounts\?\.length \?\? 0\) > 1 && !given\.utr &&/);
});
test('the pages read the phase: a spinner only while something is asked, and no payment word of their own', () => {
  const p = src('screens/Payments.tsx'); assert.match(p, /phaseOf\(/); assert.match(p, /payTitle\(/); assert.match(p, /paySay\(/);
  for (const f of ['screens/Payments.tsx', 'screens/Transactions.tsx', 'screens/MyWallet.tsx', 'components/DirectPay.tsx']) assert.doesNotMatch(src(f), /'Payment (successful|failed|cancelled)'/, `${f}: say it with lib/paySay`);
});
test('a request for money back: each state in plain words, and a part of a payment is called a part', () => {
  const said = ['requested', 'approved', 'refunded', 'rejected', 'failed'].map(status => askedSay({ status }, t)); assert.equal(new Set(said).size, 5); for (const s of said) assert.doesNotMatch(s, /finance|—|support/i, s);
  assert.equal(askedSay({ status: 'on_hold' }, t), 'on_hold'); assert.equal(askedAmount({ status: 'refunded', orderAmount: 10_000, refund: { id: 'r', amount: 3_333, status: 'processed' } }, rs), '₹33.33 / ₹100');
  assert.equal(askedAmount({ status: 'requested', orderAmount: 10_000, refund: null }, rs), '₹100'); assert.equal(askedAmount({ status: 'refunded', orderAmount: 10_000, refund: { id: 'r', amount: 10_000, status: 'processed' } }, rs), '₹100');
});
