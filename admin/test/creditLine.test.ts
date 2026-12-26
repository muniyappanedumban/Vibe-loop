import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { lineBody, lineProblem } from '../src/creditLine.ts';

const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8'), server = (f: string) => readFileSync(new URL(`../../backend/app/${f}`, import.meta.url), 'utf8');
test('a credit line: 0 ends it, at most what the server can keep', () => {
  assert.equal(lineProblem('50,000', '30', 'agency'), ''); assert.deepEqual(lineBody('50,000', '30', ' agency '), { creditLimit: 5000000, termsDays: 30, reason: 'agency' });
  for (const z of ['0', '0.00']) { assert.equal(lineProblem(z, '0', 'ended'), ''); assert.equal(lineBody(z, '0', 'ended').creditLimit, 0); }
  assert.match(lineProblem('', '30', 'agency'), /0 ends it/); assert.match(lineProblem('-5', '30', 'agency'), /0 ends it/); assert.match(lineProblem('20000001', '30', 'agency'), /At most/); assert.match(lineProblem('5', '91', 'agency'), /0 to 90/); assert.match(lineProblem('5', '30', ''), /reason/);
  assert.match(server('routes_ad_billing.py'), /creditLimit: int = Field\(ge=0, le=2_000_000_000\); termsDays: int = Field\(default=30, ge=0, le=90\)/);
});
test('the server parts that had no page have one', () => {
  assert.match(src('pages/AdsDesk.tsx'), /<CreditLine a=\{a\}/); assert.match(src('pages/TxMonitor.tsx'), /go\('void', \{ why:/); assert.match(src('pages/PayReady.tsx'), /'\/admin\/money\/live\/steps'/);
  for (const w of ['accountant check', 'one small real payment']) { assert.ok(src('pages/PayReady.tsx').includes(`'${w}'`)); assert.ok(server('pay_live.py').includes(`"${w}"`), w); }
});
