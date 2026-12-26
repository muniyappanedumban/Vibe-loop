import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { amountProblem, backLine, mayRepeat, nextStep, paiseOf, partOf, recordWord, sendWord, type Back, type Refund } from '../src/refundModel.ts';
const page = readFileSync(new URL('../src/pages/Refunds.tsx', import.meta.url), 'utf8');
const b = (x: Partial<Back> = {}): Back => ({ id: 'ord_1', name: 'Props (tips)', amount: 10_000, status: 'paid', paidAt: 1, provider: 'razorpay', test: false, send: 'hand', back: 0, coming: 0, left: 10_000, ...x });
const r = (x: Partial<Refund> = {}): Refund => ({ id: 'rf_1', orderId: 'ord_1', amount: 3_333, reason: '', status: 'requested', providerRef: null, requestedBy: 'a', processedBy: null, at: 1, processedAt: null, name: 'Props (tips)', orderAmount: 10_000, orderStatus: 'paid', provider: 'razorpay', test: false, send: 'hand', ...x });

test('an amount that can\'t be read is a mistake, never "all of it"', () => {
  assert.equal(paiseOf(''), null); assert.equal(paiseOf(' 99.50 '), 9_950); assert.equal(paiseOf('1,250'), 125_000); assert.equal(paiseOf('0.1'), 10); assert.equal(paiseOf('19.99'), 1_999);
  for (const s of ['12.5.0', '.', '0', '0.00', '-5', '1e3', '12.345', 'abc', '₹50']) { assert.equal(paiseOf(s), undefined, s); assert.match(amountProblem(s, b()), /Type the amount in rupees/, s); }
});
test('no more than what is left, and only of a paid payment', () => {
  assert.equal(amountProblem('', b()), ''); assert.equal(amountProblem('66.67', b({ back: 3_333, left: 6_667 })), ''); assert.match(amountProblem('66.68', b({ back: 3_333, left: 6_667 })), /Only ₹66\.67/);
  assert.equal(amountProblem('', b({ status: 'voided' })), ''); assert.match(backLine(b({ status: 'voided' })), /cancelled, but ₹100 came · ₹100 can still go back/); assert.match(backLine(b({ status: 'voided', came: 9_900, left: 9_900 })), /but ₹99 came · ₹99 can still go back/);      // the money came although it was cancelled
  assert.match(amountProblem('', b({ status: 'voided', left: 0 })), /Only a paid payment/); assert.match(amountProblem('', b({ status: 'voided', left: 0, back: 10_000 })), /Everything has gone back/);
  assert.match(amountProblem('', b({ left: 0, coming: 10_000 })), /on its way/); assert.match(amountProblem('', b({ status: 'refunded', left: 0 })), /has gone back already/); assert.match(amountProblem('', b({ status: 'chargeback', left: 0 })), /Only a paid payment/);
});
test('one line says what the payment was, what went back and what is left', () => {
  assert.equal(backLine(b({ test: true, back: 3_333, coming: 1_000, left: 5_667 })), 'Props (tips), ₹100 · test payment, no real money · ₹33.33 has gone back · ₹10 is on its way back · ₹56.67 can still go back');
  assert.equal(partOf(r()), '₹33.33 of ₹100'); assert.equal(partOf(r({ amount: 10_000 })), '₹100'); assert.equal(partOf(r({ orderAmount: undefined })), '₹33.33');
});
test('the way the money leaves: a test payment with one button, a real one by hand unless the switch is on', () => {
  assert.equal(sendWord(r({ send: 'test' })), 'Give back (test payment)'); assert.equal(sendWord(r({ send: 'gateway' })), 'Send back now'); assert.equal(sendWord(r()), null); assert.equal(sendWord(r({ send: 'gateway', status: 'processing' })), null); assert.equal(sendWord(r({ send: undefined })), null);
  assert.match(nextStep(r()), /payment company’s own page/); assert.match(nextStep(r({ provider: 'upi_direct' })), /UTR/); assert.match(nextStep(r({ status: 'processing', providerRef: 'x' })), /changes by itself/); assert.match(nextStep(r({ status: 'processing' })), /second person/); assert.equal(nextStep(r({ status: 'processed' })), '');
});
test('the button names the sum, so an empty field is never a surprise', () => {
  assert.equal(recordWord('', b()), 'Record a refund of all ₹100'); assert.equal(recordWord('99.50', b()), 'Record a refund of ₹99.50'); assert.equal(recordWord('', b({ back: 3_333, left: 6_667 })), 'Record a refund of all ₹66.67'); assert.equal(recordWord('66.67', b({ left: 6_667 })), 'Record a refund of all ₹66.67'); assert.equal(recordWord('12.5.0', b()), 'Record a refund');
  assert.match(page, /setAmount\(''\); setReason\(''\); setLine\(''\); setId\(''\); setAsked\(''\);/, 'after one is written down the form is empty: a second tap writes nothing'); assert.match(page, /\|\| !why \|\|/, 'never without a reason');
});
test('a refund that failed is offered again only while nothing has taken its place', () => {
  const f = r({ status: 'failed' }); assert.equal(mayRepeat(f), true); assert.match(nextStep(f), /^No money went back\. If it still has to, record it again\.$/);
  assert.equal(mayRepeat({ ...f, again: 'rfd_2' }), false); assert.equal(nextStep({ ...f, again: 'rfd_2' }), 'Done again with rfd_2.'); assert.equal(mayRepeat({ ...f, again: 'mistake' }), false); assert.match(nextStep({ ...f, again: 'mistake' }), /by mistake\. Nothing was sent/);
  assert.equal(mayRepeat({ ...f, orderStatus: 'refunded' }), false); assert.equal(mayRepeat(r()), false); assert.match(page, /\{mayRepeat\(x\) \? <button/);
});
test('real money is never sent without one more question, and only by somebody who may approve refunds', () => {
  assert.match(page, /x\.send === 'gateway' && !await sure\(/); assert.match(page, /includes\('refunds\.approve'\) === true/); assert.match(page, /\{may && x\.status === 'requested' \?[^\n]{0,200}onClick=\{send\}/); assert.match(page, /disabled=\{busy \|\| !!problem/);
});
test('from the list of payments: what happened, what the payer reads, and the way to the refund', () => {
  const list = readFileSync(new URL('../src/pages/TxMonitor.tsx', import.meta.url), 'utf8'); assert.match(list, /The payer reads:/); assert.match(list, /#\/refunds\?order=\$\{encodeURIComponent\(o\.id\)\}/); assert.match(page, /\.get\('order'\)/); assert.match(list, /'upi_direct'\]\.map/);
});
