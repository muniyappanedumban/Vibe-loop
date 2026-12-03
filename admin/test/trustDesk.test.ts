import { test } from 'node:test';
import assert from 'node:assert/strict';
import { checkDecision, docDecision, keepProblem, viewProblem, type Check, type Doc } from '../src/trustDesk.ts';

const d: Doc = { id: 'td1', kind: 'aadhaar', last4: '1234', status: 'in_review', reason: null, files: 1, userId: 'u1', seen: 4, at: 1 };
const k: Check = { id: 'tk1', kind: 'trusted_business', slab: 'local', scope: 'glow', docs: ['td1'], status: 'in_review', reason: null, userId: 'u1', seen: 2, at: 1 };

test('R123 desk: a file view needs a real reason', () => {
  assert.notEqual(viewProblem('check'), null); assert.equal(viewProblem('Matching the name for check tk1'), null); assert.notEqual(viewProblem('x'.repeat(301)), null);
});

test('R123 desk: decisions carry seen; refusals need a reason; unmasked Aadhaar is the fixed refusal', () => {
  assert.deepEqual(docDecision(d, 'accept', '').body, { action: 'accept', reason: '', seen: 4 });
  assert.equal(docDecision(d, 'refuse', ' ').problem, 'Tell the person why');
  assert.deepEqual(docDecision(d, 'refuse', '', { unmaskedAadhaar: true }).body, { action: 'refuse', code: 'unmasked_aadhaar', reason: '', seen: 4 });
  assert.equal(docDecision({ ...d, kind: 'pan' }, 'refuse', '', { unmaskedAadhaar: true }).problem, 'Only for Aadhaar pictures');
  assert.deepEqual(checkDecision(k, 'approve', '').body, { action: 'approve', reason: '', seen: 2 });
  assert.equal(checkDecision(k, 'unable', '').problem, 'Tell the person why');
});

test('R123 desk: retention ranges match the server', () => {
  assert.equal(keepProblem('docFileKeepDays', 30), null); assert.notEqual(keepProblem('docFileKeepDays', 91), null);
  assert.equal(keepProblem('consentKeepDays', 1095), null); assert.notEqual(keepProblem('consentKeepDays', 100), null);
});
