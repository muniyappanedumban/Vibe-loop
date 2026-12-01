import { test } from 'node:test';
import assert from 'node:assert/strict';
import { addressProblem, indianMobile, isPin, joinAddress, taxIdProblem } from '../src/india.ts';

test('Indian mobile numbers become +91 and nothing else passes', () => {
  for (const ok of ['9876543210', '+91 98765 43210', '0 98765-43210', '919876543210']) assert.equal(indianMobile(ok), '+919876543210', ok);
  for (const bad of ['5876543210', '98765', '+1 415 555 0100', '+44 7911 123456', '98765432101']) assert.equal(indianMobile(bad), null, bad);
  assert.equal(indianMobile('  '), '');
});
test('PIN is six digits, not starting with 0', () => {
  assert.ok(isPin('636701')); assert.ok(!isPin('036701')); assert.ok(!isPin('94105')); assert.ok(!isPin('63670a'));
});
test('GSTIN or PAN, optional', () => {
  assert.equal(taxIdProblem(''), null); assert.equal(taxIdProblem('abcde1234f'), null); assert.equal(taxIdProblem('33ABCDE1234F1Z5'), null);
  assert.ok(taxIdProblem('12-3456789')); assert.ok(taxIdProblem('00ABCDE1234F1Z5'));
  assert.ok(taxIdProblem('33ABCDE1234F1X5'));
});
test('the address needs a state and a PIN once anything is filled in', () => {
  const e = { line: '', city: '', state: '', pin: '' };
  assert.equal(addressProblem(e), null);
  assert.ok(addressProblem({ ...e, line: '12 Main Rd' }));
  assert.ok(addressProblem({ ...e, line: '12 Main Rd', state: 'TN', pin: '12' }));
  assert.equal(addressProblem({ line: '12 Main Rd', city: 'Dharmapuri', state: 'Tamil Nadu', pin: '636701' }), null);
  assert.equal(joinAddress({ line: '12 Main Rd', city: 'Dharmapuri', state: 'Tamil Nadu', pin: '636701' }), '12 Main Rd, Dharmapuri, Tamil Nadu 636701');
});
