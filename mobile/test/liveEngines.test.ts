import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { clipSecs, DRAWN_PEOPLE, forPage, heard, MAY_PHOTO, ownOf, pageAddress, readable, startValues, tell, TYPED, WORDS_ONLY } from '../src/lib/liveEngines'; import { LIVE } from '../src/lib/liveEngines.data'; import { monthsOf, photosOf, weekOf } from '../src/lib/liveReal';
test('the admin\'s value counts only inside its limits; the page gets its own numbers', () => {
  assert.deepEqual(startValues('portalWindow', undefined), { to: 'Lake', r: 92 });
  assert.deepEqual(startValues('portalWindow', { portalTo: 'Loft', portalSize: 500 }), { to: 'Loft', r: 92 });
  assert.deepEqual(startValues('signGlass', { signInk: 'Red', signReplay: false }), { i: 'Gold', rp: false });
  assert.deepEqual(forPage('rackFocus', { b: 130 }), { b: 1.3 }); assert.deepEqual(forPage('titleBehind', { w: 'OOTY', st: 'Solid' }), { w: 'OOTY', st: 'Solid' });
  assert.equal(clipSecs({ liveClipSecs: 99 }), 5); assert.equal(clipSecs({ liveClipSecs: 8 }), 8);
});
test('every engine has a page id, and typed words have a limit', () => {
  assert.equal(new Set(Object.values(LIVE).map(e => e.id)).size, Object.keys(LIVE).length);
  for (const k of Object.keys(LIVE) as (keyof typeof LIVE)[]) { const c = ownOf(k).map(o => o.c); assert.equal(new Set(c).size, c.length); for (const t of TYPED[k] ?? []) assert.ok(t.n > 0 && !c.includes(t.c)); }
});
test('what goes in is one safe call; what comes back is only a picture, a clip or a short word', () => {
  assert.equal(pageAddress('https://a.example/', 'hologram'), 'https://a.example/live-engine?k=hologram');
  const s = tell({ o: { w: 'a"\u2028</script>' } }); assert.ok(!s.includes('\u2028') && s.endsWith('true;')); const got: any[] = []; new Function('window', s)({ LVin: (m: any) => got.push(m) }); assert.deepEqual(got, [{ o: { w: 'a"\u2028</script>' } }]);
  assert.equal(heard('no'), null); assert.equal(heard('{"shot":"https://x.example/a.jpg"}'), null); assert.equal(heard('{"clip":"data:text/html;base64,AAAA"}'), null);
  assert.deepEqual(heard('{"ready":true,"gl":true}'), { ready: true, gl: true }); assert.ok(heard('{"shot":"data:image/jpeg;base64,AAAA"}')); assert.ok(heard('{"clip":"data:video/mp4;codecs=avc1;base64,AAAA"}'));
});
test('real facts: a week of shares, months in India time, only photos of a chat', () => {
  const names = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'], week = [3, 4, 5, 6, 0, 1, 2].map((d, i) => ({ d, n: i * 2 }));
  assert.deepEqual(weekOf(week, names)!.at(-1), { day: 'Wed', part: 1 }); assert.equal(weekOf(week, names)![0].part, 0); assert.equal(weekOf(week.map(x => ({ ...x, n: 0 })), names), null); assert.equal(weekOf(undefined, names), null);
  assert.deepEqual(monthsOf([Date.UTC(2026, 10, 30, 20)], 'en'), ['December 2026']);
  assert.deepEqual(photosOf([{ kind: 'snap', at: 1, attachment: { url: 'a' } }, { kind: 'file', at: 2, attachment: { url: 'b', mime: 'video/mp4' } }, { kind: 'file', at: 3, attachment: { url: 'c', mime: 'image/png' } }, { at: 4 }]), [{ url: 'c', at: 3 }]);
});

// 27 Dec: "Flame dial" was shown as "Chain dial" and "Drop curtain" as "Post curtain", because the plain-names list also reads the names of the engines.
test('the plain-names list leaves the names of the engines as they are written', async () => {
  const { skyCopy } = await import('../src/lib/skyCopy.ts'); const { readdirSync } = await import('node:fs'); const dir = new URL('../src/components/engines/live27/', import.meta.url);
  const from = [new URL('../src/screens/Engines.tsx', import.meta.url), ...readdirSync(dir).filter(f => f.endsWith('.tsx')).map(f => new URL(f, dir))]; let n = 0;
  for (const f of from) for (const m of readFileSync(f, 'utf8').matchAll(/title: \$t\(K \+ '\w+', '([^'\\]+)'\)/g)) { n++; assert.equal(skyCopy(m[1]), m[1]); }
  assert.ok(n >= 80, `${n} names read`);
});
test('less motion: only a real finger keeps a standing picture moving', async () => {
  const read = (n: string) => readFileSync(new URL(`../../backend/app/assets/live/${n}`, import.meta.url), 'utf8');
  assert.match(read('host.js'), /LV\.run==='still'&&v\.t>1\.2&&!\(v\.p\.d&&v\.p\.real\)/); assert.match(read('core.js'), /LV\.run==='still'&&this\.t>1\.2\)\{if\(this\.p\.d&&!this\.p\.real\)/);
});
test('two buttons beside each other go under each other on a narrow phone, so no word is cut', () => {
  const D = new URL('../src/components/engines/', import.meta.url);
  for (const f of ['LivePhoto', 'WeekRecap', 'AutoCollage', 'MirrorLens', 'PhotoBooth', 'LoopCode', 'VibeDeck', 'live27/craft', 'live27/crowd', 'live27/move'])
    for (const line of readFileSync(new URL(`${f}.tsx`, D), 'utf8').split('\n')) if ((line.match(/<Btn /g) ?? []).length > 1 && /flexDirection: 'row'/.test(line)) assert.doesNotMatch(line, /<Btn[^>]*style=\{\{ flex: 1 \}\}/, f);
});
test('the week card that says "Use as a story" opens Create as a story', () => {
  const read = (f: string) => readFileSync(new URL(f, import.meta.url), 'utf8');
  assert.match(read('../src/components/engines/WeekRecap.tsx'), /toCreate\(navigation, f, 'week', 'story'\)/); assert.match(read('../src/lib/toCreate.ts'), /mode \? \{ mode \}/); assert.match(read('../src/screens/Studio.tsx'), /params\.mode === 'story'\) setMode\('story'\)/);
});
test('the film page: Closer and Whole film stand on the dark table with a ground of their own', () => {
  const s = readFileSync(new URL('../src/screens/StudioEditor.tsx', import.meta.url), 'utf8');
  for (const k of ['closer', 'whole']) assert.ok(s.includes(`style={{ backgroundColor: C.surface }} title={w('${k}'`), k);
});
test('a value kept in tenths is read as a clock or as seconds', () => {
  assert.equal(readable('keyHour', 186), '18:36'); assert.equal(readable('dreamHour', 50), '5:00'); assert.equal(readable('touchSecs', 36), '3.6'); assert.equal(readable('globeSway', 36), undefined); assert.equal(readable('keyHour', undefined), undefined);
  for (const f of ['roadWords', 'cityWords']) assert.doesNotMatch(readFileSync(new URL(`../src/components/engines/live27/${f}.ts`, import.meta.url), 'utf8'), /in tenths|Tenths of/);
});

test('an engine that draws people without a photo says so', () => {
  for (const k of DRAWN_PEOPLE) assert.ok(WORDS_ONLY.includes(k) || MAY_PHOTO.includes(k), k + ' is a photo engine and says "example" already');
  const js = ['g_crowd', 'g_craft'].map(f => readFileSync(new URL('../../backend/app/assets/live/' + f + '.js', import.meta.url), 'utf8')).join('');
  for (const [k, id] of [['frontRow', 'front'], ['foleyPads', 'foley'], ['thirdUmpire', 'umpire'], ['nextBall', 'nextball'], ['crowdLights', 'stadium']] as const) {
    const m = js.match(new RegExp("E\\('" + id + "',.*?\\],\\[([^\\]]*)\\]", 's')); assert.ok(m, k + ' drawing not found');
    assert.match(m![1], /'(p_|s_crowd|l_)/, k + ' draws a person');
  }
});
