import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { beatToken, lineToken, MOODS, parseEngine, relayToken } from '../src/engines/core';
import { limbs, lineOf, LOW, near, placeOf, soundText, untilChecked, voicesFor } from '../src/lib/live27/beatReal';
const src = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
const rings = (n: number) => ({ bpm: 100, grid: [0, 1, 2, 3].map(i => Array.from({ length: 8 }, (_, k) => i < n && k === i)) });
test('a relay card says how many layers are done, and only when the rings agree', () => {
  for (const n of [1, 2, 3, 4]) assert.deepEqual(parseEngine(relayToken(rings(n), n)), { t: 'relay', beat: rings(n), done: n });
  assert.equal(parseEngine(relayToken(rings(2), 3)), null); assert.equal(parseEngine(relayToken(rings(3), 2)), null); assert.equal(parseEngine('[[relay:40|80000000|1]]'), null); assert.equal(parseEngine('[[relay:100|80000000|0]]'), null); assert.equal(parseEngine('[[relay:100|80000000|1]] hi'), null);
  assert.deepEqual(parseEngine(beatToken(MOODS.happy)), { t: 'beat', beat: { bpm: 112, grid: MOODS.happy.grid } }); assert.equal(parseEngine('[[beat:112|00000000]]'), null);      // the older card stays as it was
});
test('a singer becomes a line of 48 heights, whatever the octave; too little is no line', () => {
  const sing = (f: number) => Array.from({ length: 100 }, (_, i) => ({ at: i * 0.1, hz: f * 2 ** ([0, 2, 4][Math.floor(i / 10) % 3] / 12) })), a = lineOf(sing(110))!, b = lineOf(sing(220))!;
  assert.equal(a.length, 48); assert.deepEqual(a, b); assert.equal(a[47], -1); assert.ok(a.every(v => v >= -1 && v < 36)); assert.equal(Math.max(...a) - Math.min(...a.filter(v => v >= 0)), 4);
  assert.deepEqual(parseEngine(lineToken(a)), { t: 'line', line: a }); assert.equal(lineOf([{ at: 1, hz: 200 }]), null); assert.equal(lineOf([]), null); assert.equal(parseEngine(`[[line:${'-'.repeat(48)}]]`), null); assert.equal(parseEngine('[[line:abc]]'), null);
});
test('a deep and a high voice stand at the same place when they sing the note of the line', () => {
  const l = Array.from({ length: 48 }, () => 12), at = (hz: number) => placeOf(l, hz, 2); assert.ok(Math.abs(at(LOW) - at(LOW * 4)) < 1e-9); assert.ok(Math.abs(at(LOW * 2) - 136 / 270) < 1e-9); assert.ok(at(LOW * 2 * 2 ** (3 / 12)) > at(LOW * 2)); assert.equal(near(26, 12), 14);
});
test('the dancer is a mirror: the hand on the left of the room is on the left of the picture; unseen feet are said', () => {
  const p = Array.from({ length: 33 * 4 }, (_, i) => (i % 4 === 3 ? 90 : 0)), put = (i: number, x: number, y: number) => { p[i * 4] = x; p[i * 4 + 1] = y; }; put(11, 180, -480); put(15, 700, -480); put(12, -180, -480); put(16, -180, 20); put(27, 100, 850); put(23, 100, 0); put(24, -100, 0); put(28, -100, 850);
  const l = limbs(p)!; assert.ok(l[0][0] < 60 && l[0][1] === 200); assert.ok(l[1][0] === 208 && l[1][1] > 300); assert.deepEqual(l[2], [164, 424]); p[28 * 4 + 3] = 10; assert.equal(limbs(p), null); assert.equal(limbs([]), null);
});
test('sounds for the page: a label that is safe, and never more than fits, mine first', () => {
  assert.equal(soundText('AA', 'audio/mpeg; x=1'), 'data:audio/mpeg;base64,AA'); assert.equal(soundText('AA', 'text/html"><'), 'data:audio/mp4;base64,AA'); assert.equal(soundText('AA'), 'data:audio/mp4;base64,AA');
  const v = (id: string, n: number, mine = false) => ({ id, mine, sound: 'x'.repeat(n) }); assert.deepEqual(voicesFor([v('a', 5), v('b', 5), v('c', 3, true)], 9).map(x => x.id), ['c', 'a']);
});
test('a voice is given only after a yes, and neither a voice nor a body is sent in dance and duet', () => {
  const s = src('src/components/engines/live27/beat.tsx'), part = (a: string, b: string) => s.slice(s.indexOf(a), s.indexOf(b));
  assert.equal(s.split('uploadMedia(').length, 2); assert.match(s, /yes: true/); assert.match(part('const give', 'const back'), /uploadMedia/); assert.match(s, /title=\{\$t\(K \+ 'yes', 'Yes, give my voice'\)\}[^\n]*onPress=\{\(\) => void give\(\)\}/); assert.equal(s.split('give()').length, 2);
  for (const p of [part('function DanceTrail', '// ---- beat relay'), part('// ---- duet line', 'export const beatPages')]) assert.doesNotMatch(p, /uploadMedia|call\(|fetch\(|console\./);
  const page = src('../backend/app/assets/live/g_craft.js'); for (const n of ['Amma', 'Kaavya', 'Meera', 'Ravi']) assert.ok(!page.includes(n), n);
});
test('every word the six draw has its words in the phone\'s language', () => {
  const page = src('../backend/app/assets/live/g_craft.js'), six = page.slice(page.indexOf('/* ---- music and dance')), w = src('src/components/engines/live27/craftWords.ts') + src('src/components/engines/LivePhoto.tsx'), said = new Set<string>();
  for (const m of six.matchAll(/TR?\((?:x,)?([^;]*?)\)[;,.}]/g)) for (const q of m[1].matchAll(/'([A-Z{][^'#]{2,})'/g)) said.add(q[1]); assert.ok(said.size > 20);
  for (const q of said) assert.ok(w.includes(`'${q}':`) || w.includes(`${q}:`), q);
});
test('while the file is being checked the page waits with the same upload', async () => {
  const no = Object.assign(new Error('x'), { body: { detail: { code: 'checking' } } }); let n = 0, w = 0; const rest = async () => {};
  assert.equal(await untilChecked(async () => { if (++n < 4) throw no; return 'ok'; }, () => { w++; }, () => true, rest), 'ok'); assert.deepEqual([n, w], [4, 3]);
  n = 0; await assert.rejects(untilChecked(async () => { n++; throw new Error('full'); }, () => {}, () => true, rest), /full/); assert.equal(n, 1); n = 0; await assert.rejects(untilChecked(async () => { n++; throw no; }, () => {}, () => n < 2, rest)); assert.equal(n, 2);
  n = 0; await assert.rejects(untilChecked(async () => { n++; throw no; }, () => {}, () => true, rest, 5)); assert.equal(n, 6);
  assert.match(src('src/components/engines/live27/beat.tsx'), /c\.url \?\?= \(await uploadMedia\(/);
});
test('a recording does not stay on the phone, and a given voice can always be taken back', () => {
  const s = src('src/components/engines/live27/beat.tsx'); assert.match(s, /was\.uri !== c\?\.uri\) dropTake\(was\)/); assert.match(s, /new File\(c\.uri\)\.delete\(\)/); assert.match(s, /useEffect\(\(\) => \(\) => \{ if \(!sending\.current\)/); assert.match(s, /'No, delete it'\)\} disabled=\{busy\} onPress=\{\(\) => setClip\(null\)\}/);
  const m = src('src/components/MyVoices.tsx'); assert.doesNotMatch(m, /useSwitch|useFeature/); assert.match(m, /'DELETE', `\/conv\/\$\{encodeURIComponent\(m\.convId\)\}\/choir\/me`/); assert.match(src('src/screens/Consents.tsx'), /<MyVoices \/>/); assert.equal(s.split('<MyVoices />').length, 3);      // in the list of chats and beside every refusal
  assert.match(s, /<ReportFlag type="choir" id=\{v\.clip\} mine=\{v\.mine\}>/); assert.match(s, /hide\(v\.id, true\)/);
});
test('new facts for the picture do not end a saving that is under way', () => { assert.match(src('src/components/engines/LivePhoto.tsx'), /if \(m\.cut\) \{ before\.current = null; setPhoto\(true\); if \(doing\.current === 'photo'\) free\(\); return; \}/); });
