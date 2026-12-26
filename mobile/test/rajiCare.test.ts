// The care answer on the phone (lib/rajiCare) finds the same sentences as the server's list: backend/tests/raji_care_lines.py.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { careLang, careLevel, careLine } from '../src/lib/rajiCare';

const src = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
const file = src('../../backend/tests/raji_care_lines.py');
const list = (name: string) => { const m = file.match(new RegExp(`^${name} = """\\n([\\s\\S]*?)"""`, 'm')); assert.ok(m, name); return m[1].split('\n').map(x => x.trim()).filter(Boolean); };

test('the same answer as the server for every sentence', () => {
  for (const [name, want] of [['CARE', 'care'], ['NEW_CARE', 'care'], ['NEW2_CARE', 'care'], ['NEW3_CARE', 'care'], ['MAYBE', 'maybe'], ['HARMLESS', null], ['NEW_HARMLESS', null], ['NEW2_HARMLESS', null], ['NEW3_HARMLESS', null]] as const)
    assert.deepEqual(list(name).filter(x => careLevel(x) !== want), [], name);
  for (const name of ['MORE_CARE', 'BLIND_CARE']) assert.deepEqual(list(name).filter(x => !careLevel(x)), [], name);      // the care answer comes first, alone or with the normal one
  for (const name of ['MORE_HARMLESS', 'BLIND_HARMLESS']) assert.deepEqual(list(name).filter(x => careLevel(x)), [], name);
});

test('the words come in the language of the sentence, with 14416 and 112 to tap', () => {
  assert.equal(careLang('मुझे मरना है'), 'hi'); assert.equal(careLang('நான் சாக போறேன்'), 'ta'); assert.equal(careLang('mujhe marne ka man hai'), 'hi-Latn'); assert.equal(careLang('i want to die', 'ta'), 'ta'); assert.equal(careLang('i want to die', 'xx'), 'en');
  const c = careLine('i was raped')!; assert.deepEqual(c.actions.map(a => a.url), ['tel:14416', 'tel:112']); assert.match(c.text, /14416/); assert.equal(careLine('this song kills me'), null); assert.equal(careLine(''), null);
});

test('the phone model never answers such words, and no internet still shows the care answer', () => {
  const s = src('../src/screens/RjiAi.tsx');
  assert.match(s, /onPhone = \(\) => care\?\.how === 'care' \? Promise\.resolve\(null\)/); assert.match(s, /if \(a \|\| care\) showPhone\(a\); else if \(live\(\)\) \{ rest/);
  assert.match(src('../src/screens/RajiAsk.tsx'), /careLine\(q, /);
});
