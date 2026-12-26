import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { handedBody, handedProblem, ruleForm, ruleOf, ruleProblem, ruleSays, type Handed } from '../src/payoutTaxModel.ts';

const none = ruleForm(), typed = { rate: '5', noPan: '20', from: '5,000', whole: true, section: '194-O' };
test('no rate is suggested, and an empty rule holds nothing back', () => {
  assert.deepEqual(none, { rate: '', noPan: '', from: '', whole: false, section: '' }); assert.equal(ruleOf(none).bps, null); assert.equal(ruleProblem(none, ''), ''); assert.match(ruleSays(none), /nothing is held back/);
});
test('a rule is read as it was typed, and shown again the same way', () => {
  const r = ruleOf(typed); assert.deepEqual(r, { bps: 500, noPanBps: 2000, fromPaise: 500000, whole: true, section: '194-O' }); assert.deepEqual(ruleForm(r), { ...typed, from: '5000' });
  assert.match(ruleSays(typed), /^5% is held back once .* over ₹5,000, then of all payouts of that year\. Without a checked PAN it is 20%\.$/);
  assert.match(ruleSays({ ...typed, noPan: '', whole: false }), /only of what is above it\. A creator without a checked PAN has to add it/);
});
test('a rate needs the CA’s reference; a slip of the finger is never “no rate”', () => {
  assert.match(ruleProblem(typed, ' '), /CA’s reference/); assert.equal(ruleProblem(typed, 'CA letter 12'), '');
  for (const rate of ['5%', '31', '-1', 'five', '1.234']) assert.match(ruleProblem({ ...typed, rate }, 'CA letter 12'), /number from 0 to 30/); assert.match(ruleProblem({ ...typed, from: 'x' }, 'CA letter 12'), /in rupees/);
  assert.match(ruleProblem({ ...typed, rate: '' }, 'CA letter 12'), /Without the first rate/);
});
test('tax paid to the government is never more than the books owe', () => {
  const owed = { gst: 180000, tds: 5000, credit: 30000 }, f: Handed = { kind: 'gst', amount: '1,800', credit: '300', day: '2026-12-20', reference: 'CPIN 123', reason: 'GSTR-3B of November' }, at = '2026-12-26';
  assert.equal(handedProblem(f, owed, at), ''); assert.deepEqual(handedBody(f), { kind: 'gst', amount: 180000, credit: 30000, day: '2026-12-20', reference: 'CPIN 123', reason: 'GSTR-3B of November' });
  assert.match(handedProblem({ ...f, amount: '1800.01' }, owed, at), /The books owe ₹1,800/); assert.match(handedProblem({ ...f, credit: '301' }, owed, at), /₹300 of input tax credit/); assert.match(handedProblem({ ...f, amount: '' }, owed, at), /in rupees/);
  assert.match(handedProblem({ ...f, day: '2026-12-27' }, owed, at), /future/); assert.match(handedProblem({ ...f, day: '' }, owed, at), /day/); assert.match(handedProblem({ ...f, reference: '12' }, owed, at), /challan/); assert.match(handedProblem({ ...f, reason: '' }, owed, at), /what it was for/);
  assert.match(handedProblem({ ...f, kind: 'tds' }, owed, at), /The books owe ₹50/); assert.equal(handedBody({ ...f, kind: 'tds', amount: '50' }).credit, 0);
});
test('what is typed, sent and compared is the amount after tax', () => {
  const s = readFileSync(new URL('../src/pages/PayoutSend.tsx', import.meta.url), 'utf8');
  assert.equal(s.match(/amountIs\(amt, sent\(p!?\)\)/g)?.length, 2); assert.doesNotMatch(s, /amountIs\(amt, p!?\.amount\)/); assert.match(s, /Send \$\{rs\(sent\(p\)\)\} of real money/); assert.match(s, /`\/admin\/payouts\/\$\{encodeURIComponent\(id\)\}\/failed`/);
});
