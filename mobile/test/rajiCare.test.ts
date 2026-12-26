// The care answer on the phone (lib/rajiCare) finds the same sentences as the server's list: backend/tests/raji_care_lines.py.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { careLang, careLevel, careLine, careUrgent } from '../src/lib/rajiCare';

const src = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
const file = src('../../backend/tests/raji_care_lines.py');
const list = (name: string) => { const m = file.match(new RegExp(`^${name} = """\\n([\\s\\S]*?)"""`, 'm')); assert.ok(m, name); return m[1].split('\n').map(x => x.trim()).filter(Boolean); };

test('the same answer as the server for every sentence', () => {
  for (const [name, want] of [['CARE', 'care'], ['NEW_CARE', 'care'], ['NEW2_CARE', 'care'], ['NEW3_CARE', 'care'], ['MAYBE', 'maybe'], ['HARMLESS', null], ['NEW_HARMLESS', null], ['NEW2_HARMLESS', null], ['NEW3_HARMLESS', null]] as const)
    assert.deepEqual(list(name).filter(x => careLevel(x) !== want), [], name);
  for (const name of ['MORE_CARE', 'BLIND_CARE', 'BLIND2_CARE']) assert.deepEqual(list(name).filter(x => !careLevel(x)), [], name);      // the care answer comes first, alone or with the normal one
  for (const name of ['MORE_HARMLESS', 'BLIND_HARMLESS', 'BLIND2_HARMLESS']) assert.deepEqual(list(name).filter(x => careLevel(x)), [], name);
});

test('the words come in the language of the sentence, with 14416 and 112 to tap', () => {
  assert.equal(careLang('मुझे मरना है'), 'hi'); assert.equal(careLang('நான் சாக போறேன்'), 'ta'); assert.equal(careLang('mujhe marne ka man hai'), 'hi-Latn'); assert.equal(careLang('i want to die', 'ta'), 'ta'); assert.equal(careLang('i want to die', 'xx'), 'en');
  const c = careLine('i was raped')!; assert.deepEqual(c.actions.map(a => a.url), ['tel:14416', 'tel:112']); assert.match(c.text, /14416/); assert.equal(careLine('this song kills me'), null); assert.equal(careLine(''), null);
});

test('it has already happened: 112 first and short, 14416 second', () => {
  assert.deepEqual(list('URGENT').filter(x => !careUrgent(x)), []); for (const n of ['NOT_NOW', 'HARMLESS', 'MORE_HARMLESS', 'BLIND_HARMLESS']) assert.deepEqual(list(n).filter(x => careUrgent(x)), [], n);
  const c = careLine('அவ விஷம் குடிச்சிட்டா')!; assert.equal(c.lang, 'ta'); assert.deepEqual(c.numbers, ['112', '14416']); assert.deepEqual(c.actions.map(a => a.url), ['tel:112', 'tel:14416']); assert.ok(c.text.indexOf('112') < c.text.indexOf('14416'));
  assert.deepEqual(careLine('i was raped')!.numbers, ['14416', '112']);
});

test('a translation nobody has read stands between the number and the English line', () => {
  const D = JSON.parse(src('../src/lib/rajiCareList.ts').split('export default ')[1].trim().replace(/;$/, '')), q = 'நான் சாக போறேன்', id = 'ta|care';
  const draft = `14416\n${D.say.ta}\n\n${D.say.en}`; assert.equal(careLine(q)!.text, draft); assert.equal(careLine(q, null, {})!.text, draft); assert.equal(careLine(q, null, { [id]: 'other' })!.text, draft);
  assert.equal(careLine(q, null, { [id]: D.marks[id] })!.text, D.say.ta); assert.equal(careLine('அவ விஷம் குடிச்சிட்டா', null, { [id]: D.marks[id] })!.text, `112\n${D.urgent.ta}\n\n${D.urgent.en}`);
  assert.equal(careLine('i want to die')!.text, D.say.en);
  for (const f of ['RjiAi', 'RajiAsk']) assert.doesNotMatch(src(`../src/screens/${f}.tsx`), /careLine\((?!.*careRead)/);
});

test('the phone model never answers such words, and no internet still shows the care answer', () => {
  const s = src('../src/screens/RjiAi.tsx');
  assert.match(s, /onPhone = \(\) => care\?\.how === 'care' \|\| care\?\.numbers\[0\] === '112' \? Promise\.resolve\(null\)/); assert.match(s, /if \(a \|\| care\) showPhone\(a\); else if \(live\(\)\) \{ rest/);
  assert.match(src('../src/screens/RajiAsk.tsx'), /careLine\(q, /);
});

test('a long text of repeats is read at once, it never stops the chat', () => {
  careLevel('hello');
  for (const [start, again] of [['jst ', 'to be '], ['had ', 'all the '], ['standing ', 'edge of the ']]) {
    const text = (start + again.repeat(1500)).slice(0, 5000); let best = 9e9;
    for (let i = 0; i < 5; i++) { const t = performance.now(); careLevel(text); best = Math.min(best, performance.now() - t); }
    assert.ok(best < 250, `${again}${best}`);      // 35 to 60 ms here; a busy computer needs more, and the old fault took seconds or never ended
  }
});
