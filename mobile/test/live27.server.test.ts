// The live engines of a live, the shop and the helper, drawn from what our server really answers: live27.server.json is written and checked by backend/tests/test_live27_facts.py with a real
// live, store, order, sale and visit. Each fact goes the way it goes in the app (lib/live27/*Real.ts), then into the page itself (liveRun.ts). Whether a person likes it: nothing here can say that.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs'; import vm from 'node:vm';
import { part, parts, read } from './liveRun'; import { LIVE } from '../src/lib/liveEngines.data'; import type { LiveKey } from '../src/lib/liveEngines';
import { roomsOf, stationsOf } from '../src/lib/live27/crowdReal'; import { showOf } from '../src/lib/live27/cityReal'; import { doorOf, roomThings } from '../src/lib/live27/craftReal';
import { cityOf, clothSaid, curtainLive, curtainSale, doorFacts, duelRounds, isCloth, isDish, jewelOf, shineOf, warmFacts } from '../src/lib/live27/shopReal';
const S = JSON.parse(readFileSync(new URL('./live27.server.json', import.meta.url), 'utf8')), boxes: Record<string, any> = {};
const file = Object.fromEntries(parts.flatMap(f => [...read(f).matchAll(/^E\('(\w+)'/gm)].map(m => [m[1]!, f])));
/** A few seconds of one engine with these facts: what is seen, and what a finger on each place it offers sends to the app. null = the page does not take the facts. */
const RUN = `(id,data)=>{const e=ENG.find(q=>q.id===id),acts=[];NOW=1;LV.run='full';LV.quiet=true;LV.act=(n,v)=>acts.push([n,v]);PULSE.length=0;LV.album=null;LV.own=false;if(!(LV.data=REALLY[id](data)))return null;
  const cv=canvas(W,H,true),v=new View(e,fresh(e),cv).start(),go=n=>{for(let i=0;i<n;i++){v.idle=0;v.step(1/30);NOW+=1/30;v.draw();}};go(20);const px=[...cv.px];for(const q of [...v.old]){const x=q[1]+q[3]/2,y=q[2]+q[4]/2;v.user(x,y,1);go(2);v.user(x,y,0);go(20);}return{px,acts:JSON.parse(JSON.stringify(acts))};}`;
function draw(k: LiveKey, data: unknown): { px: number[]; acts: [string, unknown][] } {
  const id = LIVE[k].id, f = file[id]!; const r = vm.runInContext(RUN, (boxes[f] ??= part(f)))(id, data); assert.ok(r, `${k}: the page does not take what the server says`);
  assert.ok(r.px.some((v: number) => v > 0) && r.px.every(Number.isFinite), `${k}: nothing is drawn`); return r;
}
const cards = S.cards as any[], money = (n: number | null) => (n === null ? '' : `Rs ${n / 100}`), goods = cards.map(p => ({ name: p.name, price: money(p.price), out: p.stock === 0, p: -1 }));
test('liveDial and roomRadar: the running lives, and only the voice rooms on the radar', () => {
  const all = stationsOf(S.live, 'with {name}'), rooms = roomsOf(S.live, 'with {name}'), ids = S.live.map((v: any) => v.id);
  assert.deepEqual([all.length, rooms.length, all[1]!.voice], [2, 1, true]); assert.ok(all.every(r => r.line.startsWith('with ')));
  for (const [k, l] of [['liveDial', all], ['roomRadar', rooms]] as const) for (const [n, v] of draw(k, { rooms: l }).acts) if (n === 'open') assert.ok(ids.includes(v), `${k} opens a live that is not there`);
});
test('crowdCharge and stageLights: the counted taps, and a tap is one of the five', () => {
  const t = S.reactions.totals as Record<string, number>, total = Object.values(t).reduce((a, n) => a + n, 0); assert.equal(total, 3);
  draw('crowdCharge', { total }); draw('crowdCharge', { total: 0 }); for (const [n, v] of draw('stageLights', { sent: t }).acts) if (n === 'react') assert.ok(String(v) in t, String(v)); draw('stageLights', { sent: Object.fromEntries(Object.keys(t).map(k => [k, 0])) });
});
test('hotSeat: only a question that was asked can be caught', () => {
  const qs = S.questions.filter((q: any) => !q.answered).map((q: any) => ({ id: q.id, text: q.text, up: q.votes }));
  for (const host of [true, false]) for (const [n, v] of draw('hotSeat', { qs, now: null, host }).acts) if (n === 'pick') assert.ok(qs.some((q: any) => q.id === v)); draw('hotSeat', { qs, now: qs[0], host: true });
});
test('streetStage: the show of the local group, running and over', () => { for (const over of [false, true]) draw('streetStage', { show: showOf(S.street[0], over) }); });
test('dropCurtain: a sale with its room, and a planned live', () => {
  const c = curtainSale(S.curtainSale, S.curtainSale.now)!, l = curtainLive(S.curtainLive, S.curtainLive.now)!; assert.deepEqual([c.left, c.wait, c.turn, c.line, l.asked, l.go], [5, 1, 0, true, 1, false]);
  draw('dropCurtain', { ...c, close: 1, name: 'Dal', price: 'Rs 50', at: '10:00', p: -1 }); draw('dropCurtain', { ...l, live: true, at: '10:00', p: -1 });
});
test('doorClock and warmClock: the marks of the store', () => {
  const f = doorFacts(S.orderPart, s => s.state)!, w = warmFacts(S.orderPart)!; assert.equal(f.steps.filter(s => s.at).length, 3); assert.equal(f.over, false); assert.ok(w.packed && !w.left && !w.here);
  draw('doorClock', { ...f, note: '', what: 'Rice', collect: false }); draw('warmClock', { ...w, name: 'Rice', p: -1, collect: false });
});
test('shopAisle, livingWindow and cartBeat: the things of the store', () => {
  assert.equal(goods.length, 2); draw('shopAisle', { items: goods, bag: 0, said: '' }); draw('livingWindow', { store: S.store.name, open: S.store.open, items: goods }); draw('cartBeat', { items: S.cart.map((x: any) => ({ name: x.name, p: -1 })) });
});
test('productDuel: a round only for what both have', () => {
  const [a, b] = cards, r = duelRounds(a, b, { price: 'Price', stars: 'Stars', near: 'Near', money: n => String(n), km: n => `${n} km`, star: s => String(s) }); assert.deepEqual(r.map(x => x.name), ['Price', 'Near']);      // nobody gave stars yet
  draw('productDuel', { a: { name: a.name, p: -1 }, b: { name: b.name, p: -1 }, rounds: r });
});
test('surpriseDish and kitchenCity: what an open kitchen near sells', () => {
  const l = cards.filter(isDish); assert.ok(l.length); draw('surpriseDish', { dishes: l.map(p => ({ name: p.name, store: p.store.name, price: money(p.price), veg: p.veg === 'veg', p: -1 })) });
  const t = cityOf(S.near, () => null); assert.equal(t.length, 1); assert.equal(t[0]!.fast, null); draw('kitchenCity', { list: t.map(q => ({ name: q.name, x: q.x, y: q.y, near: q.near, fast: q.fast, line: '1 km', time: '' })) });
});
test('pauseShop and groupStreet: the tagged products, and a window for each person', () => {
  assert.ok(S.tags.every((p: any) => p.title && p.price.display && p.store.name)); draw('pauseShop', { items: S.tags.map((p: any) => ({ name: p.title, price: p.price.display, store: p.store.name, out: p.stock === 0, p: -1 })) });
  const g = S.groupBuys[0]; assert.ok(g.people > 0 && g.productId && g.state === 'open'); draw('groupStreet', { name: 'Rice', need: g.need, have: g.have, people: g.people, mine: !!g.mine, open: true, note: '' });
});
test('clothTouch, fitFilm and jewelLight: the store\'s own words', () => {
  const said = clothSaid(S.cloth.details); assert.ok(isCloth(S.cloth) && shineOf(said) === 'Silk' && S.cloth.pictures.length); draw('clothTouch', { close: 1, name: S.cloth.name, price: money(S.cloth.price), cloth: said, f: shineOf(said), looks: [0] });
  draw('fitFilm', { close: 1, pick: [0, 0], items: [{ name: S.cloth.name, price: money(S.cloth.price), f: shineOf(said), p: 0 }] }); const j = jewelOf(S.jewel.details, S.jewel.name)!; assert.deepEqual([j.m, j.k, j.size], [1, 'gold', '4 mm']); draw('jewelLight', { ...j, name: S.jewel.name, price: money(S.jewel.price), p: -1 });
});
test('pointRoom and doorEye: the kinds of help, and the helper on the way', () => {
  const l = roomThings(S.homeKinds); assert.ok(l.length); for (const [n, v] of draw('pointRoom', { things: l.map(({ id, name }) => ({ id, name })) }).acts) if (n === 'help') assert.ok(l.some(x => x.id === v));
  const d = doorOf(S.visit, S.visit.times.way + 60_000)!; assert.equal(d.state, 'way'); draw('doorEye', d); draw('doorEye', doorOf({ ...S.visit, step: 'here' }, 1)!);
});
test('nothing is drawn from an answer that says nothing', () => { for (const k of ['liveDial', 'roomRadar', 'hotSeat', 'streetStage', 'dropCurtain', 'shopAisle', 'jewelLight', 'doorEye'] as LiveKey[]) { const f = file[LIVE[k].id]!; assert.equal(vm.runInContext(RUN, (boxes[f] ??= part(f)))(LIVE[k].id, {}), null, k); } });
