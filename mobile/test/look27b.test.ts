import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { atTop, FEELS, feelsOn, isFeel, piece, tint, turnTo, went } from '../src/engines/feelRules.ts'; import { reactionMoji } from '../src/lib/vibemoji.ts'; import { reactionTotal } from '../src/lib/reactionCount.ts';
const file = (f: string) => readFileSync(new URL(`../${f}`, import.meta.url), 'utf8');
test('the app and the server know the same five, and they fit the table', () => { const py = file('../backend/app/user_app.py').match(/^FEELS = \[(.*?)\]/m)![1]!.match(/f_\w+/g); assert.deepEqual(py, [...FEELS]); for (const k of FEELS) assert.ok(k.length <= 10 && isFeel(k)); assert.ok(!isFeel('heart') && !isFeel('m7') && !isFeel(undefined)); });
test('a feeling is one like in the number, and an older page shows the heart', () => { assert.equal(reactionTotal({ reactions: { heart: 2, f_calm: 1, m9: 1 } }), 4); assert.equal(reactionMoji('f_calm'), 7); });
test('only what staff left on', () => { assert.deepEqual(feelsOn(['calm', 'gone']), ['f_calm']); assert.deepEqual(feelsOn([]), []); });
test('the ring: every mood can be brought to the top by the short way, from any turn', () => {
  for (const n of [3, 5, 7, 12, 13]) for (let i = 0; i < n; i++) for (const d of [-1000, -90, 0, 33, 719]) { const t = turnTo(d, i, n); assert.equal(atTop(t, n), i); assert.ok(Math.abs(t - d) <= 180.0001); }
  assert.equal(Math.round(went(170, -170)), 20); assert.equal(Math.round(went(-170, 170)), -20);
});
test('neighbours differ in colour, also where the ring closes, and white words stay readable', () => {
  const lum = (c: string) => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16) / 255).map(v => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)).reduce((a, v, i) => a + v * [0.2126, 0.7152, 0.0722][i]!, 0);
  for (let n = 3; n < 30; n++) for (let i = 0; i < n; i++) { assert.notEqual(tint(i, n), tint((i + 1) % n, n), `${n} ${i}`); assert.ok(1.05 / (lum(tint(i, n)) + 0.05) >= 4.5, tint(i, n)); }
  assert.ok(!/NaN/.test(piece(100, 60, -30, 30)));
});
test('off means as before: a tap opens the picker, the moods are a list', () => { const s = file('src/screens/Social.tsx'); assert.match(s, /feels \? \(setPick\(false\), st\.react\(p\.id, mine \?\? 'heart'\)\) : setPick\(!pick\)/); assert.match(s, /\{pick && feels \? <FeelDial[^]*?: pick \? \(/); assert.match(file('src/components/MoodSearch.tsx'), /wheel && !list \?/); });
