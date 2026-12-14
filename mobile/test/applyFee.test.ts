import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { feeLine, footerMode, payLabel } from '../src/lib/applyFee';
test('pay first while a fee is set and not paid', () => {
  assert.equal(footerMode(null, undefined), 'send');
  assert.equal(footerMode(4900, { paid: false, refund: null }), 'pay');
  assert.equal(footerMode(4900, { paid: true, refund: null }), 'send');
  assert.equal(payLabel(4900), 'Pay fee ₹49');
});
test('refund state is told plainly', () => {
  assert.match(feeLine(4900, { paid: true, refund: { status: 'requested', amount: 4900 } }), /being returned/);
  assert.match(feeLine(4900, { paid: true, refund: { status: 'processed', amount: 4900 } }), /was returned/);
  assert.match(feeLine(4900, undefined), /comes back to you/);
});
test('the form screen wires the fee route, the 402 and the pay sheet', () => {
  const s = readFileSync(new URL('../src/screens/LeadFormFill.tsx', import.meta.url), 'utf8');
  assert.match(s, /\/f\/\$\{encodeURIComponent\(code\)\}\/fee/);
  assert.match(s, /e\?\.status === 402/);
  assert.match(s, /<PaySheet order=\{pay\}/);
});
