// The shop's page engines run here as they are, on a canvas that only remembers what was written on it.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs'; import vm from 'node:vm';
const read = (n: string) => readFileSync(new URL(`../../backend/app/assets/live/${n}`, import.meta.url), 'utf8');
function page(id: string, data: any, more: { still?: boolean; say?: Record<string, string>; album?: number; o?: object } = {}) {
  const texts: string[] = [], pics: string[] = [], acts: [string, unknown][] = []; const canvas = (): any => { const x: any = new Proxy({ canvas: null, measureText: (s: string) => ({ width: s.length * 0.1 }), getTransform: () => ({ a: 1, b: 0, d: 1, e: 0, f: 0 }), fillText: (s: string) => texts.push(s), createLinearGradient: () => ({ addColorStop() {} }), createRadialGradient: () => ({ addColorStop() {} }), createImageData: (w: number, h: number) => ({ data: new Uint8Array(w * h * 4) }) } as any, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } }); const c: any = { width: 360, height: 480, getContext: (k: string) => (k === '2d' ? x : null) }; x.canvas = c; return c; };
  const box: any = vm.createContext({ document: { createElement: canvas }, Image: class {}, setTimeout: () => 0, navigator: {}, cv: canvas(), act: (n: string, v: unknown) => { acts.push([n, v]); }, look: (n: string) => { pics.push(n); }, more, data });
  vm.runInContext(`${read('core.js')}\n${read('real.js')}\n${read('g_shop.js')}
    const e=ENG.find(q=>q.id===${JSON.stringify(id)}),O={...fresh(e),...(more.o||{})};LV.act=act;img=n=>{look(n);return null;};LV.run=more.still?'still':'full';LV.say=more.say||{};if(more.album)LV.album=LL(more.album).map(()=>CV(270,360));
    if(data)LV.data=REALLY[e.id](data);const v=new View(e,O,cv).start();v.idle=0;
    globalThis.P={v,LV,step:(n=1,dt=.05)=>{for(let i=0;i<n;i++){v.step(dt);NOW+=dt;}},tell:d=>{LV.data=REALLY[e.id](d);}};`, box);
  const P = box.P; return { ...P, acts, pics, S: P.v.S, draw: () => { texts.length = 0; P.v.draw(); return [...texts]; }, tap: (x: number, y: number) => { P.v.draw(); P.v.user(x, y, 0); P.v.user(x, y, 1); P.step(); P.v.user(x, y, 0); P.step(); } };
}
const things = (n: number, f: (i: number) => object = () => ({})) => Array.from({ length: n }, (_, i) => ({ name: `Thing ${i}`, p: -1, ...f(i) }));
const road = (more: object = {}) => ({ steps: [{ name: 'Ordered', at: 1 }, { name: 'Accepted', at: 2 }, { name: 'Ready to collect', at: 3 }, { name: 'Collected' }], what: 'Next', ...more });
test('a standing picture has everything at once, and a clock goes on', () => {
  const d = page('deal', { name: 'Rice', need: 10, have: 9, people: 9, open: true }, { still: true }); d.step(2); assert.equal(d.draw().length > 0, true); d.tell({ name: 'Rice', need: 10, have: 10, people: 10, mine: true, open: true }); d.step(60); const t = d.draw(); assert.ok(t.includes('10 of 10 so far') && t.includes('Leave'));
  const f = page('fridge', { have: things(12), dishes: [] }, { still: true }); f.step(1); assert.equal(f.draw().filter((s: string) => s.startsWith('Thing')).length, 12); assert.equal(page('race', road()).S.clock, true); assert.equal(page('heat', { packed: 1, name: 'Dosa' }).S.clock, true);
});
test('what is still moving says so, and always comes to an end', () => {
  const D: [string, any, number, number][] = [['party', null, 180, 350], ['unbox', null, 0, 0], ['duel', { a: { name: 'A' }, b: { name: 'B' }, rounds: [{ name: 'Price', a: '1', b: '2', w: 0 }] }, 0, 0], ['aisle', { items: things(4) }, 0, 0], ['apart', { dish: 'Pongal', parts: things(3) }, 180, 200], ['crave', null, 0, 0], ['cloche', { dishes: things(2) }, 0, 0], ['heat', { packed: Date.now() - 600_000, name: 'Dosa' }, 0, 0], ['kitchens', { list: things(3, i => ({ x: i * 4, y: 3 })) }, 318, 446], ['susan', { people: things(2), dishes: things(4, () => ({ who: [true] })) }, 0, 0], ['flame', { levels: ['Mild', 'Hot'], at: 0, name: 'Dosa' }, 0, 0], ['pause', { items: things(2) }, 0, 0], ['hours', { dishes: things(2, () => ({ from: 0, to: 1439 })) }, 0, 0]];
  for (const [id, d, x, y] of D) { const p = page(id, d, { still: true }); p.step(2); if (x) { p.tap(x, y); if (id !== 'party') assert.equal(p.S.busy(), true, id); } let n = 0; while (p.S.busy() && n++ < 800) { p.step(); p.draw(); } assert.ok(n < 800, id); }
});
test('words of people and shops stay as they are; our own are translated', () => {
  const say = Object.fromEntries(['Next', 'Price', 'Open', 'Level', 'You', 'Hot', 'Mild', 'Warm', 'Pizza', 'packed', 'left out', 'The next time is not known yet', 'Nothing is made at this hour'].map(s => [s, '#' + s])), of = (id: string, d: any, n = 1, m: object = {}) => { const p = page(id, d, { say, ...m }); p.step(n); return p.draw(); };
  const ok = (t: string[], own: string, ours?: string) => { assert.ok(t.includes(own), own); assert.ok(!t.includes('#' + own), own); if (ours) assert.ok(t.includes('#' + ours), ours); };
  ok(of('race', road()), 'Ordered', 'The next time is not known yet'); assert.ok(of('race', road({ over: true })).includes('Next')); ok(of('deal', { name: 'Next', need: 9, have: 1, open: true }), 'Next'); ok(of('fridge', { have: [{ name: 'Open' }], dishes: [{ name: 'Pizza', miss: [], i: 0 }, { name: 'B', miss: [], i: 1 }] }, 200), 'Pizza', 'Next');
  ok(of('beat', { items: [{ name: 'Hot' }] }), 'Hot'); ok(of('duel', { a: { name: 'Level' }, b: { name: 'You' }, rounds: [{ name: 'Price', a: 'Hot', b: 'Mild', w: 1 }] }, 28), 'You'); ok(of('apart', { dish: 'Pizza', parts: [{ name: 'Hot', amount: 'Mild' }, { name: 'You', amount: '1', out: true }] }), 'Pizza');
  ok(of('heat', { packed: 1, name: 'Pizza' }), 'Pizza', 'packed'); ok(of('kitchens', { list: [{ name: 'Next', line: 'Near' }] }), 'Next', 'Open'); ok(of('susan', { people: [{ name: 'You' }, { name: 'Next' }], dishes: [{ name: 'Pizza', price: '1', who: [] }] }), 'Pizza'); ok(of('flame', { levels: ['Mild', 'Hot'], at: 1, name: 'Pizza' }), 'Hot');
  ok(of('pause', { items: [{ name: 'Open', price: 'Next' }] }), 'Open'); ok(of('hours', { store: 'Pizza', dishes: [{ name: 'Hot', from: 0, to: 0 }] }), 'Hot'); assert.ok(of('flame', null).includes('#Warm'));
});
test('the flame shows no level until one is chosen, and the calmest can be chosen', () => {
  const d = (at: number) => ({ levels: ['Mild', 'Medium', 'Hot'], at, name: 'Dosa' }), p = page('flame', d(-1)); p.step(5); assert.ok(p.draw().includes('Not chosen yet')); assert.deepEqual(p.acts, []);
  const a = Math.PI * 0.85; p.tap(180 + Math.cos(a) * 118, 330 + Math.sin(a) * 118); assert.deepEqual(p.acts, [['level', 0]]); p.tell(d(0)); p.step(5); assert.ok(p.draw().includes('Mild')); assert.equal(p.acts.length, 1); p.tell(d(-1)); p.step(5); assert.ok(p.draw().includes('Not chosen yet')); assert.equal(p.acts.length, 1);
});
test('an order the buyer fetches is no delivery', () => {
  const now = Date.now(), t = page('race', road({ collect: true }), { o: { c: 'Time left' } }); t.tell({ ...road({ collect: true }), steps: [{ name: 'Ordered', at: now - 1000 }, { name: 'Ready to collect', at: now }, { name: 'Collected', about: now + 60_000 }] }); t.step(); const w = t.draw(); assert.ok(w.includes('about, until you collect it') && !w.includes('about, until your door')); assert.ok(t.pics.includes('o_bag') && !t.pics.includes('o_scooter')); const home = page('race', road()); home.draw(); assert.ok(home.pics.includes('o_scooter'));
  const end = { steps: [{ name: 'Ordered', at: 1 }, { name: 'Collected', at: 2 }] }, last = (c: boolean) => { const p = page('race', { ...end, collect: c }); p.step(); return p.draw(); }; assert.ok(last(true).includes('from order to pick-up') && last(false).includes('from order to door'));
  const h = (c: boolean) => { const p = page('heat', { packed: 1, here: 2, name: 'Dosa', collect: c }); p.step(); return p.draw(); }; assert.ok(h(true).includes('collected') && h(false).includes('at your door'));
});
test('the fridge tells the app its limit; the cart tells two lines of one name apart; one thing comes out of the box once', () => {
  const f = page('fridge', { have: things(1), dishes: [] }, { o: { mx: 3 } }); f.step(3); assert.deepEqual(f.acts, [['most', 3]]);
  const b = page('beat', { items: [{ name: 'Shirt' }, { name: 'Shirt' }] }); b.step(); b.tap(180, 70); assert.ok(b.draw().includes('1 things from your cart are playing'));
  const u = page('unbox', { name: 'Lamp', n: 1 }, { album: 2 }); let n = 0; u.v.x.clip = () => { n++; }; const cut = u.v; cut.draw(); cut.user(96, 262, 0); cut.user(96, 262, 1); for (let x = 96; x < 280; x += 20) { cut.user(x, 230, 1); u.step(); } u.step(40); n = 0; u.draw(); assert.equal(n, 1);
});
