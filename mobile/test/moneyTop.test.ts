import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { pieces, ringOf, settledOf, stateOf } from '../src/lib/moneyRing.ts';
const file = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
test('the bar shows only real amounts, the largest first', () => { assert.deepEqual(pieces([{ name: 'a', value: 5 }, { name: 'b', value: 0 }, { name: 'c', value: -3 }, { name: 'd', value: 9 }, { name: 'e', value: NaN }]).map(p => p.name), ['d', 'a']); });
test('only a confirmed payment closes the ring', () => {
  for (const p of ['paid', 'part_back', 'back', 'taken_back'] as const) assert.equal(ringOf(p).full, 1);
  for (const p of ['unpaid', 'checking', 'utr', 'utr_refused', 'late', 'unsure', 'failed', 'expired', 'cancelled', 'owed'] as const) assert.ok(ringOf(p).full < 1, p);
  assert.equal(ringOf('utr').tone, 'wait'); assert.equal(ringOf('failed').tone, 'bad');
});
test('switch off: every money page draws what it drew, and the payment page wears no festival', () => {
  const t = file('components/MoneyTop.tsx'); assert.match(t, /useSwitch\('loopLook'\)/); assert.match(t, /if \(!on\) return children/); assert.match(t, /if \(!on\) return null/); assert.doesNotMatch(t + file('screens/Payments.tsx'), /festival[A-Z(]/);
  for (const f of ['MyBills', 'Transactions', 'Money2', 'Earn', 'MyAccess']) assert.match(file(`screens/${f}.tsx`), /<MoneyTop /, f); assert.match(file('screens/Payments.tsx'), /<PayRing /);
});
test('a refund, payout details and a shared cost look finished only when they are', () => {
  for (const s of ['refunded', 'verified']) assert.equal(stateOf(s).full, 1); for (const s of ['requested', 'approved', 'pending', 'rejected', 'failed', 'something new']) assert.ok(stateOf(s).full < 1, s);
  assert.equal(settledOf([]), 0); assert.equal(settledOf([{ share: 50, settled: true }, { share: 50, settled: false }]), 0.5);
  for (const f of ['Memberships', 'MyPlan', 'Money2']) assert.match(file(`screens/${f}.tsx`), /<PrintBand /, f); for (const f of ['PayoutDetails', 'Money2', 'Addons']) assert.match(file(`screens/${f}.tsx`), /<StateRing /, f); assert.match(file('screens/JoinFee.tsx'), /<PayRing /);
});
test('creator and business pages: tiles and prints only with the look on, every door leads somewhere', () => {
  const h = file('components/HubTiles.tsx'); assert.match(h, /useSwitch\('loopLook'\); if \(!on\) return children/); for (const f of ['BusinessHub', 'StudioHub']) assert.match(file(`screens/${f}.tsx`), /<HubTiles doors=/, f);
  for (const f of ['CreatorHub', 'CreatorBooks']) assert.match(file(`screens/${f}.tsx`), /<MoneyTop /, f); assert.match(file('components/UI.tsx'), /const tiles = useSwitchUI\('loopLook'\)/);
});
test('the newest pattern on work pages: rings and tall cards only with the look on, the old bar without it', () => {
  const a = file('ads/screens.tsx'), o = file('screens/OutboxScreen.tsx'); assert.match(a, /ring \? null : <SpendBar/); assert.match(a, /if \(!on \|\| !\(budget > 0\)\) return null/); assert.match(o, /looped \? null : <Bar /);
  for (const f of ['screens/BusinessTeam.tsx', 'screens/OutboxScreen.tsx', 'components/StudioProjects.tsx']) assert.match(file(f), /looped = useSwitch\('loopLook'\)/, f);
});
