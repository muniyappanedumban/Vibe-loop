// Brand QR Connect: the link a code opens and its scan total.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { qrLink, scansTotal } from '../src/lib/adQr.ts';

test('the full link joins the server address and the code path once', () => {
  assert.equal(qrLink('https://api.example.in/', '/q/abc'), 'https://api.example.in/q/abc');
  assert.equal(qrLink('https://api.example.in', 'q/abc'), 'https://api.example.in/q/abc');
});

test('scans add up per day and ignore anything that is not a count', () => {
  assert.equal(scansTotal({ '20430': 3, '20431': 2 }), 5);
  assert.equal(scansTotal({ a: -1, b: Number.NaN as unknown as number }), 0);
  assert.equal(scansTotal(undefined), 0);
});
