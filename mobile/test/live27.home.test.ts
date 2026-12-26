// The home part of the live engines: its rules, and its page engines run as they are on a canvas that only remembers what was written on it.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs'; import vm from 'node:vm';
import { breath, firstName, hung, kiteDue, kiteFest, kiteFrom, KITES, kiteOf, MIC_MOST, petKind, wishOf } from '../src/lib/live27/homeReal';
const read = (n: string) => readFileSync(new URL(`../../backend/app/assets/live/${n}`, import.meta.url), 'utf8');
function page(id: string, data: any, more: { still?: boolean; say?: Record<string, string>; o?: object; photo?: 'grey' | 'colour' } = {}) {
  const texts: string[] = [], pics: string[] = [], acts: [string, unknown][] = []; const canvas = (): any => { const x: any = new Proxy({ canvas: null, measureText: (s: string) => ({ width: s.length * 0.1 }), getTransform: () => ({ a: 1, b: 0, d: 1, e: 0, f: 0 }), fillText: (s: string) => texts.push(s), createLinearGradient: () => ({ addColorStop() {} }), createRadialGradient: () => ({ addColorStop() {} }), createImageData: (w: number, h: number) => ({ data: new Uint8Array(w * h * 4) }), getImageData: (_x: number, _y: number, w: number, h: number) => ({ data: Uint8Array.from({ length: w * h * 4 }, (_, i) => (more.photo === 'colour' && i % 4 === 0 ? 240 : 100)) }) } as any, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } }); const c: any = { width: 360, height: 480, getContext: (k: string) => (k === '2d' ? x : null) }; x.canvas = c; return c; };
  const box: any = vm.createContext({ document: { createElement: canvas }, Image: class {}, setTimeout: () => 0, navigator: {}, cv: canvas(), act: (n: string, v: unknown) => { acts.push([n, v]); }, look: (n: string) => { pics.push(n); }, more, data });
  vm.runInContext(`${read('core.js')}\n${read('shaders.js')}\n${read('real.js')}\n${read('g_home.js')}
    const e=ENG.find(q=>q.id===${JSON.stringify(id)}),O={...fresh(e),...(more.o||{})};LV.act=act;img=n=>{look(n);return LV.own?{width:300,height:400}:null;};LV.run=more.still?'still':'full';LV.say=more.say||{};LV.own=!!more.photo;
    if(data)LV.data=REALLY[e.id](data);const v=new View(e,O,cv).start();v.idle=0;
    globalThis.P={v,LV,O,step:(n=1,dt=.05)=>{for(let i=0;i<n;i++){v.step(dt);NOW+=dt;}},tell:d=>{LV.data=REALLY[e.id](d);}};`, box);
  const P = box.P; return { ...P, acts, pics, S: P.v.S, draw: () => { texts.length = 0; P.v.draw(); return [...texts]; }, tap: (x: number, y: number) => { P.v.draw(); P.v.user(x, y, 0); P.v.user(x, y, 1); P.step(); P.v.user(x, y, 0); P.step(); } };
}
const sky = (m: object = {}) => ({ n: 3, wishes: [{ i: '2026-12-26:0123456789ab', w: 'Peace' }, { i: '2026-12-26:ba9876543210', w: 'Rain' }], mine: null, open: true, draft: 'For Amma', ...m }), kite = (there: object | null = null) => ({ friend: { name: 'Zed' }, there });
test('without a photo or without data nobody is drawn, never a sample person', () => {
  for (const [id, w] of [['storm9', 'Choose a photo first'], ['petstar', 'Choose a photo of your pet'], ['frame9', 'Choose an old photo']]) { const p = page(id, null); p.step(3); p.tap(180, 200); assert.ok(p.draw().includes(w), id); assert.deepEqual(p.pics.filter((n: string) => /^p_/.test(n)), []); }
  assert.doesNotMatch(read('g_home.js'), /p_(moti|riya|meera|arjun|gurbaaz|raghav|nila|ishaan|kabir)|face\(/);
  for (const [id, d] of [['lantern', { n: '3', wishes: [] }], ['lantern', { n: 3 }], ['kite', { friend: {} }], ['lamp9', { sec: 'x' }]] as [string, any][]) { const p = page(id, ({ lantern: sky(), kite: kite(), lamp9: { sec: 1 } } as any)[id]); assert.ok(p.LV.data); p.tell(d); assert.equal(p.LV.data, null, id); }
});
test('lantern sky: the real number, a light let go by hand, and my own light', () => {
  const p = page('lantern', sky()); p.step(2); assert.ok(p.draw().includes('3 lights today')); assert.ok(page('lantern', sky({ n: 1 })).draw().includes('1 light today')); assert.ok(page('lantern', sky({ n: 0 })).draw().includes('No lights yet today'));
  p.v.user(180, 400, 0); p.v.user(180, 400, 1); p.step(); p.v.user(180, 200, 1); p.step(30); p.v.user(180, 200, 0); p.step(); assert.deepEqual(p.acts, [['release', true]]);
  p.tell(sky({ n: 4, mine: { w: 'For Amma' } })); p.step(); assert.equal(p.S.busy(), true); p.step(200); const t = p.draw(); assert.ok(t.includes('Your light') && t.includes('For Amma') && !t.includes('Pull your light up')); assert.equal(p.S.busy(), false);
  const q = page('lantern', sky({ open: false })); q.v.user(180, 400, 0); q.v.user(180, 400, 1); q.step(); q.v.user(180, 200, 1); q.step(30); q.v.user(180, 200, 0); q.step(); assert.deepEqual(q.acts, []); assert.ok(q.draw().includes('The sky opens on a festival of lamps'));
});
test('lantern sky: a tap on a light with words names that wish; a wish taken down asks for nothing', () => {
  const p = page('lantern', sky({ n: 90 })); const seen = new Set<string>(); for (let k = 0; k < 40 && seen.size < 2; k++) { for (let y = 20; y <= 300; y += 28) for (let x = 20; x < 350; x += 30) p.tap(x, y); p.acts.forEach((a: any) => { assert.equal(a[0], 'wish'); seen.add(a[1]); }); p.step(20); }
  assert.deepEqual([...seen].sort(), ['2026-12-26:0123456789ab', '2026-12-26:ba9876543210']);
  const d = page('lantern', sky({ wishes: [], open: false, down: true })).draw(); assert.ok(!d.includes('Pull your light up') && !d.includes('The sky opens on a festival of lamps'));
  const s = readFileSync(new URL('../src/components/engines/live27/home.tsx', import.meta.url), 'utf8'); assert.match(s, /d\.wishes\.map\(q => <Chip/); assert.match(s, /'SpeakUp', \{ target: \{ type: 'lantern', id: seen\.i \} \}/);
});
test('colour storm: a throw colours the photo and comes to rest', () => { const p = page('storm9', null, { photo: 'colour', still: true }); p.tap(180, 200); assert.equal(p.S.busy(), true); assert.equal(p.v.say(), '1 throw of colour'); p.draw(); p.step(80); assert.equal(p.S.busy(), false); });
test('kites: each phone counts its own string only, and says who is there', () => {
  const p = page('kite', kite()); p.step(3); assert.ok(p.draw().includes('Practice kite')); assert.ok(p.acts.length && p.acts.every((a: any) => kiteOf(a[1])));
  p.tell(kite({ x: 0.3, y: 0.4, w: 0.2, n: 5, c: 1 })); p.step(3); let t = p.draw(); assert.ok(t.includes('Zed') && !t.includes('Their string is cut'));      // an older count is no win
  p.tell(kite({ x: 0.3, y: 0.4, w: 0, n: 6, c: 1 })); p.step(1); assert.ok(p.draw().includes('Their string is cut')); p.step(100);
  p.tell(kite()); p.step(2); assert.ok(p.draw().includes('Practice kite'));
  const q = page('kite', kite({ x: 0.5, y: 0.4, w: 0, n: 0, c: 0 })); q.v.user(180, 190, 0); q.v.user(180, 190, 1); let i = 0; const cut = () => q.acts.some((a: any) => a[1].split(',')[3] === '1'); while (!cut() && i++ < 900) { q.tell(kite({ x: 0.5 + 0.22 * Math.sin(i / 3), y: 0.4, w: 0, n: 0, c: 0 })); q.step(); } assert.ok(cut(), 'my string is cut in the end'); assert.ok(q.draw().includes('Your string is cut'));
});
test('candles: breath or a finger, and they can be lit again', () => {
  const p = page('candles', null, { still: true, o: { w: 'Zed' } }); p.step(3); assert.ok(p.draw().includes('For Zed') && p.draw().includes('5 candles left')); assert.equal(p.S.busy(), false);
  p.LV.at = 1; let i = 0; while (!p.acts.length && i++ < 400) p.step(); assert.deepEqual(p.acts, [['done', true]]); p.LV.at = 0; p.step(80); assert.ok(p.draw().includes('Happy birthday')); p.tap(180, 240); p.step(); assert.ok(p.draw().includes('5 candles left'));
  p.LV.at = null; p.v.user(180, 300, 0); p.v.user(180, 300, 1); i = 0; while (p.acts.length < 2 && i++ < 600) p.step(); assert.equal(p.acts.length, 2);
  const q = page('candles', null); q.LV.at = 0.05; q.step(200); assert.ok(q.draw().includes('5 candles left'));      // a quiet room blows nothing out
});
test('pet star: a swipe brings the next film and tells the app, a tap calls', () => {
  const p = page('petstar', null, { photo: 'colour', o: { w: 'Bo', kd: 'Cat' } }); assert.ok(p.draw().includes('Bo in')); p.v.user(280, 240, 0); p.v.user(280, 240, 1); p.step(); p.v.user(120, 240, 1); p.step(); p.v.user(120, 240, 0); p.step(); assert.deepEqual(p.acts, [['own', 'fl:Star of the North']]); p.step(40); p.tap(180, 240); assert.ok(p.draw().includes('Meow'));
});
test('story lamp: the words follow the voice note', () => { const p = page('lamp9', { sec: 12 }, { still: true }); assert.ok(p.draw().includes('There was one boat…')); assert.equal(p.S.busy(), false); p.LV.at = 0.5; p.step(60); assert.ok(p.draw().includes('…and one tiger who could not swim.')); p.LV.at = 1; p.step(60); assert.ok(p.draw().includes('So they both looked at the moon.')); p.LV.at = null; p.step(); assert.ok(p.draw().includes('So they both looked at the moon.')); });
test('family frame: a guess is called a guess, a tap brings all of it', () => {
  const g = page('frame9', null, { photo: 'grey', still: true }); g.step(2); assert.ok(g.draw().includes('The colours are a guess')); g.tap(180, 200); g.step(40); assert.match(g.v.say(), /In colour/); assert.equal(g.S.busy(), false);
  const c = page('frame9', null, { photo: 'colour' }); c.step(2); assert.ok(!c.draw().includes('The colours are a guess'));
});
test('words of people stay as they are; our own are translated', () => {
  const say = { Peace: '#Peace', Practice: '#', Zed: '#Zed', 'Practice kite': '#pk', 'Happy birthday': '#hb', 'For {name}': 'க {name}', Bo: '#Bo', '{name} in': '{name} #in' }; const f = page('candles', null, { say, o: { w: 'Zed' } }); assert.ok(f.draw().includes('க Zed'));
  const k = page('kite', kite({ x: 0.5, y: 0.5, w: 0, n: 0, c: 0 }), { say }); assert.ok(k.draw().includes('Zed')); k.tell(kite()); assert.ok(k.draw().includes('#pk')); assert.ok(page('petstar', null, { say, photo: 'colour', o: { w: 'Bo' } }).draw().includes('Bo #in'));
  const m = page('lantern', sky({ mine: { w: 'Peace' } }), { say }); m.step(1); assert.ok(m.draw().includes('Peace') && !m.draw().includes('#Peace'));
});
test('every word the page draws has a translation', () => {
  const words = readFileSync(new URL('../src/components/engines/live27/homeWords.ts', import.meta.url), 'utf8'), js = read('g_home.js'); const said = new Set([...js.matchAll(/(?:hint|empty|word0|TR|T)\((?:x,)?(?:[a-z().!?>01=D&]+\?)?'([^']{3,})'/g)].map(m => m[1])); assert.ok(said.size > 12); for (const s of said) assert.ok(words.includes(`'${s}'`) || words.includes(`${s}:`), s);
});
test('the rules', () => {
  assert.deepEqual(kiteOf('0.500,0.250,0.33,1,2'), { x: 0.5, y: 0.25, w: 0.33, n: 1, c: 2 }); for (const s of ['', '1,2', '2,0,0,0,0', '0,0,0,1.5,0', '0,0,0,0,3', '0,,0,0,0', 5, 'a,b,c,d,e']) assert.equal(kiteOf(s), null, String(s)); assert.equal(kiteFrom({ x: 0.1, y: 0.1, w: 'x', n: 0, c: 0 }), null); assert.equal(kiteFrom(null), null);
  assert.equal(breath(new Float32Array(100)), 0); assert.equal(breath(new Float32Array(100).fill(0.9)), 1); assert.ok(breath(new Float32Array(100).fill(0.04)) === 0); assert.equal(breath([]), 0); assert.equal(breath([NaN]), 0);
  assert.deepEqual(wishOf('  For   Amma '), { w: 'For Amma', wrong: '' }); assert.equal(wishOf(' ').wrong, 'empty'); assert.equal(wishOf('call 98').wrong, 'signs'); assert.equal(petKind('cat'), 'Cat'); assert.equal(petKind('fish'), 'Other pet'); assert.equal(firstName(' Asha Rao '), 'Asha'); assert.equal(firstName(undefined), '');
  const day = (id: string, main = true) => ({ id, main }); assert.equal(kiteFest(day('uttarayan'), undefined), true); assert.equal(kiteFest(day('uttarayan', false), undefined), false); assert.equal(kiteFest(null, KITES), false); for (const id of ['childrens-day', 'independence-day', 'diwali']) assert.equal(kiteFest(day(id), undefined), false); assert.equal(kiteFest(day('independence-day'), ['independence-day']), true); assert.equal(kiteFest(day('uttarayan'), []), false);
  const m = (x: object) => ({ id: 'a', name: 'A', me: false, state: 'yes', shows: { photo: { url: '/m', words: 'Ooty' } }, ...x }); assert.deepEqual(hung([m({}), m({ me: true }), m({ state: 'asked' }), m({ shows: {} })]), [{ id: 'a', name: 'A', url: '/m', words: 'Ooty' }]); assert.deepEqual(hung(undefined), []);
});
test('a kite speaks on touch, now and then when it rests, and not at all to somebody who is away', () => {
  const due = (o: object) => kiteDue({ there: true, touch: false, cut: false, since: 0, ...o }); assert.ok(due({ cut: true })); assert.ok(!due({ touch: true, since: 199 }) && due({ touch: true, since: 200 })); assert.ok(!due({ since: 1999 }) && due({ since: 2000 }));
  const alone = { there: false, touch: true, cut: true, since: 60_000 }; assert.ok(!due({ ...alone, online: false })); assert.ok(due({ ...alone, online: true }) && due(alone)); assert.ok(!due({ ...alone, touch: false })); assert.ok(!due({ ...alone, online: true, since: 3999 }));
  const p = page('kite', kite({ x: 0.5, y: 0.5, w: 0, n: 0, c: 0 })); p.step(1); p.acts.length = 0; p.step(100); assert.ok(p.acts.every((a: any) => a[0] === 'drift') && p.acts.length <= 5, 'five seconds at rest');
  p.acts.length = 0; p.v.user(60, 150, 0); p.v.user(60, 150, 1); for (let i = 0; i < 20; i++) { p.v.user(60 + i * 2, 150, 1); p.step(); } const n = p.acts.filter((a: any) => a[0] === 'kite').length; assert.ok(n >= 3 && n <= 5, String(n));
});
test('less motion: the kites and the story lamp stand still by themselves', () => {
  const p = page('kite', kite(), { still: true }); p.step(80); const at = () => p.acts[p.acts.length - 1][1]; const a = at(); p.step(200); assert.equal(at(), a); assert.equal(p.S.busy(), false);
  const f = page('kite', kite({ x: 0.5, y: 0.4, w: 0, n: 0, c: 0 }), { still: true }); f.step(200); assert.equal(f.S.busy(), false, 'a friend being there moves nothing by itself');
  p.v.user(60, 150, 0); p.v.user(60, 150, 1); p.step(20); assert.notEqual(at(), a);      // a finger still moves it
  const l = page('lamp9', { sec: 12 }, { still: true }); l.LV.at = 0.1; l.step(); assert.equal(l.S.busy(), false); l.LV.at = 0.3; assert.equal(l.S.busy(), false); l.LV.at = 0.4; assert.equal(l.S.busy(), true); l.step(); assert.equal(l.S.busy(), false); assert.ok(l.draw().includes('…and one tiger who could not swim.'));
  const js = read('g_home.js'), lamp = js.slice(js.indexOf("E('lamp9'"), js.indexOf('/* ---- 133')); assert.match(lamp, /draw\(x,t0\)\{const t=calm\(\)\?0:t0/); assert.equal(lamp.match(/NOW/g)?.length, 1); assert.match(js, /sp:calm\(\)\?0:/);
});
test('what a screen reader hears is in the language of the phone, one is one', () => {
  const words = readFileSync(new URL('../src/components/engines/live27/homeWords.ts', import.meta.url), 'utf8'), say: Record<string, string> = {}; for (const m of words.slice(words.indexOf('drawn')).matchAll(/(?:'([^']+)'|\b([A-Z]\w+)): \$t\(/g)) say[m[1] ?? m[2]] = `«${m[1] ?? m[2]}»`;
  const told = [page('lantern', sky({ mine: { w: 'Peace' } }), { say }), page('lantern', sky({ n: 1 }), { say }), page('lantern', sky({ n: 0 }), { say }), page('storm9', null, { say }), page('storm9', null, { say, photo: 'colour' }), page('kite', kite(), { say }), page('kite', kite({ x: 0.5, y: 0.5, w: 0, n: 0, c: 0 }), { say }), page('candles', null, { say }), page('petstar', null, { say }), page('petstar', null, { say, photo: 'colour', o: { w: 'Bo' } }), page('lamp9', { sec: 3 }, { say }), page('frame9', null, { say }), page('frame9', null, { say, photo: 'grey' })].map(p => p.v.say());
  for (const s of told) { assert.match(s, /«/, s); assert.doesNotMatch(s.replace(/«[^»]*»/g, '').replace(/Bo|Peace/g, ''), /[A-Za-z]/, s); }
  assert.equal(page('lantern', sky({ n: 1 })).v.say(), '1 light today'); assert.equal(page('lantern', sky()).v.say(), '3 lights today');
});
test('the microphone closes when the candles are out, and after half a minute at most', () => {
  const s = readFileSync(new URL('../src/components/engines/live27/home.tsx', import.meta.url), 'utf8'), ear = readFileSync(new URL('../src/engines/useEar.ts', import.meta.url), 'utf8'); assert.equal(MIC_MOST, 30_000);
  assert.match(s, /engine="candleBlow"[^\n]*n === 'done'\) setOut/); assert.match(s, /if \(out\) ear\.stop\(\); \}, \[out\]/); assert.match(s, /setTimeout\(ear\.stop, MIC_MOST\)/);
  assert.match(ear, /if \(!here \|\| covered\) stop\(\)/); assert.match(ear, /s === 'background'\) stop\(\)/);      // leaving, a covered chat, the background
});
test('somebody who hides their writing is told that their kite is not seen', () => { const s = readFileSync(new URL('../src/components/engines/live27/homeChat.tsx', import.meta.url), 'utf8'); assert.match(s, /onEvent\('error', e => \{ if \(e\.ref === 'kite'/); assert.match(s, /no === 'hidden' \? \$t\(K \+ 'kite_hidden'/); assert.match(s, /shut: covered \|\| !!no/); });
