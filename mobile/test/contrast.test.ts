// Curated 047: the preview says what the server will say.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { checks, contrast, hueGround, inkOn, PAIRS, readOn } from '../src/lib/contrast';
test('known ratios, and a pair just under the limit is not rounded up', () => {
  assert.equal(contrast('#000000', '#FFFFFF'), 21); assert.equal(Math.round(contrast('#777777', '#FFFFFF') * 100) / 100, 4.48);
  const c = checks({ bg: '#FFFFFF', surface: '#FFFFFF', ink: '#777777', primary: '#1E4C80', accent: '#0E7C86' }); assert.deepEqual([c[0].ok, c[0].ratio], [false, 4.4]); assert.deepEqual(c.map(x => x.ok), [false, false, true, true]);
});
test('the same pairs and limits as the server', () => {
  const py = readFileSync(new URL('../../backend/app/user_themes.py', import.meta.url), 'utf8');
  for (const [fg, bg, need] of PAIRS) assert.ok(py.includes(`("${fg}", "${bg}", ${need.toFixed(1)},`), `${fg}/${bg}`);
});
test('text on a coloured ground can be read: every Mood colour, and the light blue of selected buttons in dark mode', () => {
  const people = readFileSync(new URL('../src/chat/screens/People.tsx', import.meta.url), 'utf8'); const moods = [.../const BGS = \[(.*?)\]/.exec(people)![1].matchAll(/#[0-9A-F]{6}/gi)].map(m => m[0]);
  assert.equal(moods.length, 6);
  for (const bg of [...moods, '#5FA8E8', '#FF8A3D', '#3DBE8B']) assert.ok(contrast(inkOn(bg), bg) >= 4, bg);
  assert.equal(inkOn('#173B66'), '#FFFFFF'); assert.equal(inkOn('rgb(1,2,3)'), '#FFFFFF');
});
test('what sits on an always-white ground never follows the theme', () => {
  for (const f of ['chat/screens/People.tsx', 'components/PaySheet.tsx']) assert.ok(!/<QRCode[^>]*color=\{CC?\.ink\}/.test(readFileSync(new URL('../src/' + f, import.meta.url), 'utf8')), f);
});
test('white words on a story, an album or a post without a picture: every hue is dark enough, yellow and green too', () => {
  const hex = (hsl: string) => { const [h, s, l] = hsl.match(/[\d.]+/g)!.map(Number); const f = (n: number) => { const k = (n + h / 30) % 12, a = s / 100 * Math.min(l / 100, 1 - l / 100); return Math.round(255 * (l / 100 - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)))).toString(16).padStart(2, '0'); }; return `#${f(0)}${f(8)}${f(4)}`; };
  for (let h = 0; h < 360; h++) assert.ok(contrast('#FFFFFF', hex(hueGround(h))) >= 4.5, String(h));
  assert.equal(hueGround(null), hueGround(260));
});
test('small words on a soft ground: the colour moves only as far as 4.5 to 1 needs, on light and on dark', () => {
  for (const [fg, bg] of [['#2F6BFF', '#E6ECFF'], ['#6A4DFF', '#EDEAFF'], ['#FF6A4D', '#E2EAFF'], ['#3E63DD', '#0B1022'], ['#2F6BFF', '#1F2552']]) { const c = readOn(fg, bg); assert.notEqual(c, fg); assert.ok(contrast(c, bg) >= 4.5, `${c} on ${bg}`); assert.ok(contrast(c, bg) < 6, `${c} went too far`); }
  assert.equal(readOn('#0E1838', '#FFFFFF'), '#0E1838'); assert.equal(readOn('rgba(0,0,0,.5)', '#FFFFFF'), 'rgba(0,0,0,.5)');
});
test('the money cards follow dark mode: no fixed white ground under letters that turn white', () => {
  const r = (f: string) => readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');
  assert.match(r('lib/moneyLook.ts'), /lookTotal = \(\) => \(\{ \.\.\.lookCard\(\), backgroundColor: C\.surface \}\)/); assert.ok(!/ml \? \[C\.white/.test(r('screens/Transactions.tsx')));
});
test('the numbers of a business stand on the ground of the theme: a fixed light box hid them in dark mode', () => {
  const s = readFileSync(new URL('../src/ads/cLook.tsx', import.meta.url), 'utf8'); assert.ok(!s.includes('LOOK.page')); assert.match(s, /backgroundColor: C\.bg, borderRadius: 12, padding: 8/);
});
test('small brand-blue links: 4.5 to 1 on the page and on the soft boxes, and new ones use linkInk()', async () => {
  const { linkInk } = await import('../src/lib/linkInk'); const { C } = await import('../src/theme/tokens');
  for (const g of [C.bg, C.surface, C.violetSoft]) assert.ok(contrast(linkInk(), g) >= 4.5, `${linkInk()} on ${g}`);
  const src = new URL('../src/', import.meta.url).pathname, bad: string[] = []; const { readdirSync } = await import('node:fs');
  for (const f of (readdirSync(src, { recursive: true }) as string[]).filter(x => x.endsWith('.tsx'))) for (const m of readFileSync(src + f, 'utf8').matchAll(/<Text\b[^>\n]*?color: C\.violet(?![A-Za-z])[^>\n]*?>/g)) if (!/T\.h[123]\b|fontSize: vfs\((1[89]|[2-9]\d)\)/.test(m[0])) bad.push(f);
  assert.deepEqual(bad, []);
});
test('the last small words: Save in Edit profile, quiet hours, players of a game, Earnings', () => {
  const r = (f: string) => readFileSync(new URL('../src/screens/' + f + '.tsx', import.meta.url), 'utf8');
  assert.match(r('EditProfile'), /readOn\(sky\.c\.accent, sky\.c\.surface2\)/); assert.ok(!/opacity: 0\.85[^}]*\}\}>\{quietWords/.test(r('System'))); assert.ok(!r('Earn').includes("'rgba(255,255,255,.8)', marginTop: 4"));
  for (const g of ['#F3F6FF', '#0B1022']) for (const c of ['#3E63DD', '#E5484D', '#30A46C', '#F5A524']) assert.ok(contrast(readOn(c, g), g) >= 4.5, c + g);
  for (const g of ['#6A4DFF', '#2F6BFF']) assert.ok(contrast('#FFFFFF', g) >= 4.49, g);
});
