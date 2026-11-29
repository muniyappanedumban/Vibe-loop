import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { toastClock } from '../src/lib/toastState.ts';

function fake() {
  let now = 0, id = 0; const q = new Map<number, [number, () => void]>();
  return { set: (f: () => void, ms: number) => { q.set(++id, [now + ms, f]); return id; }, clear: (t: number) => { q.delete(t); }, size: () => q.size,
    go(ms: number) { now += ms; for (const [k, [at, f]] of [...q]) if (at <= now) { q.delete(k); f(); } } };
}
const mk = () => { const t = fake(); let cur: string | null = null; const c = toastClock<string>(m => { cur = m; }, 2600, t); return { t, c, cur: () => cur }; };
test('hides after its time', () => { const x = mk(); x.c.show('a'); x.t.go(2599); assert.equal(x.cur(), 'a'); x.t.go(1); assert.equal(x.cur(), null); });
test('a newer message gets its full time', () => { const x = mk(); x.c.show('a'); x.t.go(2000); x.c.show('b'); x.t.go(2000); assert.equal(x.cur(), 'b'); x.t.go(600); assert.equal(x.cur(), null); });
test('many in a row leave one timer', () => { const x = mk(); for (let i = 0; i < 20; i++) x.c.show(String(i)); assert.equal(x.t.size(), 1); });
test('nothing happens after the screen has gone', () => { const x = mk(); x.c.show('a'); x.c.stop(); x.t.go(9999); assert.equal(x.cur(), 'a'); assert.equal(x.t.size(), 0); });
test('works again after a stop', () => { const x = mk(); x.c.show('a'); x.c.stop(); x.c.show('b'); x.t.go(2600); assert.equal(x.cur(), null); });
for (const f of ['components/UI.tsx', 'chat/ui.tsx']) test(`${f}: shared clock, announced, no timer of its own`, () => {
  const s = readFileSync(fileURLToPath(new URL('../src/' + f, import.meta.url)), 'utf8'); const i = s.search(/export function use(C)?Toast\(/); const hook = s.slice(i, s.indexOf('\n}', i));
  assert.match(hook, /useToastMessage</); assert.doesNotMatch(hook, /setTimeout/);
  assert.match(s, /accessibilityLiveRegion=\{/); assert.match(s, /accessibilityRole="alert"/);
});
test('screen readers are told on both platforms', () => { const s = readFileSync(fileURLToPath(new URL('../src/lib/useToastMessage.ts', import.meta.url)), 'utf8'); assert.match(s, /Platform\.OS === 'ios'/); assert.match(s, /announceForAccessibility/); });
