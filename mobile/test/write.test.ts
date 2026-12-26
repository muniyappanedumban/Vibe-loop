import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { alike, bytes, guess, inkOf, SCRIPT_OF, shapeOf, withSign } from '../src/engines/writeRules.ts';
import { SCRIPTS } from '../src/engines/writeData.ts';
const fx: { s: string; want: string; got: string; p: number[]; x: number[] }[] = JSON.parse(readFileSync(new URL('./fixtures/write.json', import.meta.url), 'utf8'));
test('the phone does the same sums as the script that measured the letters', () => { for (const f of fx) { const x = shapeOf(f.p); f.x.forEach((v, i) => assert.ok(Math.abs(v - x[i]!) < 0.012, `${f.s} ${f.want} ${i}: ${v} ${x[i]}`)); } });
test('and finds the same letters, in all eight kinds of letters', () => { for (const f of fx) assert.equal(guess(SCRIPTS[f.s]!, f.p)[0]!.c, f.got, f.s); assert.equal(new Set(fx.map(f => f.s)).size, 8); });
test('a letter written with a few quick points is found too', () => {
  // Tamil ப: down, along the ground, up; Tamil ட: down and to the right
  const pa = [[{ x: 60, y: 50 }, { x: 60, y: 200 }, { x: 210, y: 200 }, { x: 210, y: 50 }]], da = [[{ x: 60, y: 50 }, { x: 60, y: 200 }, { x: 230, y: 200 }]];
  assert.ok(guess(SCRIPTS.ta!, inkOf(pa)).slice(0, 3).some(g => g.c === 'ப'), JSON.stringify(guess(SCRIPTS.ta!, inkOf(pa)))); assert.ok(guess(SCRIPTS.ta!, inkOf(da)).slice(0, 3).some(g => g.c === 'ட'), JSON.stringify(guess(SCRIPTS.ta!, inkOf(da))));
});
test('a tap is no letter; the tables have the right size', () => { assert.deepEqual(guess(SCRIPTS.ta!, inkOf([[{ x: 5, y: 5 }]])), []); assert.deepEqual(inkOf([[{ x: 5, y: 5 }, { x: 6, y: 5 }, { x: 6, y: 6 }]]), []); for (const s of Object.values(SCRIPTS)) { assert.equal(bytes(s.a).length, 256 * s.ba.length); assert.equal(bytes(s.b).length, s.ba.length * s.letters.length); } for (const v of Object.values(SCRIPT_OF)) assert.ok(SCRIPTS[v]); });
test('signs: added to a letter, a new one takes the place of the old one, a dot goes behind', () => {
  const ta = SCRIPTS.ta!.signs, hi = SCRIPTS.hi!.signs; assert.equal(withSign('க', 'ா', ta), 'கா'); assert.equal(withSign('கா', 'ி', ta), 'கி'); assert.equal(withSign('க்ஷ', 'ி', ta), 'க்ஷி');
  assert.equal(withSign('का', 'ं', hi), 'कां'); assert.equal(withSign('कां', 'ि', hi), 'कि'); assert.equal(withSign('क्', 'ं', hi), 'कं'); assert.equal(withSign('अ', 'ं', hi), 'अं');
  for (const no of [undefined, ' ', 'அ', 'ஃ', 'a', '5']) assert.equal(withSign(no, 'ா', ta), null, String(no)); assert.equal(withSign('५', 'ा', hi), null);
});
test('zero and one stand behind o and l', () => { assert.deepEqual(alike(['o', 'c', 'l']), ['o', '0', 'c', 'l', '1']); });
test('the page: named in every place, nothing sent away, the chat cover first', () => {
  const read = (f: string) => readFileSync(new URL(`../${f}`, import.meta.url), 'utf8'), page = read('src/engines/Write.tsx'), rules = read('src/engines/writeRules.ts');
  assert.match(page, /withVault\('HandWrite', HandWriteScreen\)/); for (const s of [page, rules]) assert.doesNotMatch(s, /fetch\(|call\(|from '\.\.\/lib\/api'/);
  assert.match(read('App.tsx'), /HandWrite: needs\('handWrite', HandWrite\)/); assert.match(read('src/lib/meGate.ts'), /\['HandWrite', 'handWrite'\]/); assert.match(read('src/screens/MeSections.tsx'), /route: 'HandWrite'[^\n]*needs: 'handWrite'/); assert.match(read('src/engines/Touch.tsx'), /hand \? <CChip[^\n]*onOpen\('HandWrite', \{ convId \}\)/);
  for (const l of Object.keys(SCRIPTS)) assert.match(page, new RegExp(`EVERY = [^\\n]*'${l}'`)); assert.match(read('../backend/app/engines26.py'), /\("handWrite", "both", "normal"/);
});
