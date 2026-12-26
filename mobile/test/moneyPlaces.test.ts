import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { stepWords } from '../src/lib/paySay.ts';
import { creditAmount, creditWord } from '../src/lib/serviceCredits.ts';

const $t = (_: string, e: string) => e, rs = (p: number) => `₹${p / 100}`, server = (f: string) => readFileSync(new URL(`../../backend/app/${f}`, import.meta.url), 'utf8'), src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
test('every status the server writes down about a payment has a word, except the first moment', () => {
  const all = [...server('pay_orders.py').match(/^ALLOWED = \{([\s\S]*?)^\}/m)![1].matchAll(/"(\w+)"/g)].map(x => x[1]); assert.ok(all.length > 12);
  for (const s of new Set(all)) assert.equal(stepWords([{ from: 'x', to: s, at: 1 }], $t).length, s === 'creating' ? 0 : 1, s);
  assert.deepEqual(stepWords([{ from: null, to: 'creating', at: 1 }, { from: 'creating', to: 'created', at: 2 }, { from: 'created', to: 'unknown', at: 3 }, { from: 'unknown', to: 'created', at: 4 }, { from: 'created', to: 'paid', at: 5 }], $t).map(x => x.word), ['Started', 'Not confirmed', 'Not paid yet', 'Paid']);
});
test('every kind of credit entry has a word, and its amount a sign', () => {
  const kinds = [...server('service_credits.py').match(/^KINDS = \((.*)\)$/m)![1].matchAll(/"(\w+)"/g)].map(x => x[1]); assert.ok(kinds.length >= 9); for (const k of kinds) assert.notEqual(creditWord(k, $t), k, k);
  const e = { id: 1, kind: 'spend', available: -500, reserved: 0, at: 0 }; assert.equal(creditAmount(e, rs), '−₹5'); assert.equal(creditAmount({ ...e, available: 5000 }, rs), '+₹50'); assert.equal(creditAmount({ ...e, available: 0, reserved: -250 }, rs), '−₹2.5'); assert.equal(creditAmount({ ...e, available: 0 }, rs), '');
});
test('each part is only there with its switch, and asks only for the person\'s own', () => {
  const w = src('screens/MyWallet.tsx'), a = src('screens/AffiliateLinks.tsx');
  assert.match(w, /useSwitch\('myServiceCredits'\); const \[d, e, load\] = useGet<ServiceCredits>\(on, '\/me\/service-credits'\);\n  if \(!on\) return null;/); assert.match(w, /const any = \['myServiceCredits'/); assert.match(w, /<Steps key=\{pick\} id=\{pick\} \/>/);
  assert.match(a, /useSwitch\('affiliatePayout'\)[\s\S]*?if \(!on\) return;[\s\S]*?`\/affiliate\/statement\?month=\$\{m\}`[\s\S]*?if \(!on\) return null;/);
});
