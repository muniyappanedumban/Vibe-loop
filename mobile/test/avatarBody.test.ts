// People who move (features.avatarMove): every movement on every body, the lips from written words, and the lists of the page. The numbers: backend/app/assets/eye/body_fit.mjs.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readdirSync, readFileSync } from 'node:fs'; import { gunzipSync } from 'node:zlib';
import * as P from '../src/lib/live27/move';
const PEOPLE = readFileSync(new URL('../src/lib/avatarPeople.ts', import.meta.url), 'utf8').match(/PEOPLE = \[([^\]]+)\]/)![1]!.match(/\w+/g)!;
const root = new URL('../../backend/app/', import.meta.url), F: any = await import(new URL('assets/eye/body_fit.mjs', root).href);
const body = (id: string) => { const b = gunzipSync(readFileSync(new URL(`assets/live/p/${id}.bin`, root))); return F.prepare(F.readBody(b.buffer.slice(b.byteOffset, b.byteOffset + b.length))); };
const len = (a: number[], b: number[]) => Math.hypot(a[0]! - b[0]!, a[1]! - b[1]!, a[2]! - b[2]!);
test('every offered person has a small file with a whole, dressed body', () => {
  assert.deepEqual(readdirSync(new URL('assets/live/p/', root)).filter(f => f.endsWith('.bin')).map(f => f.slice(0, -4)).sort(), [...PEOPLE].sort());
  for (const id of PEOPLE) { const raw = readFileSync(new URL(`assets/live/p/${id}.bin`, root)); assert.ok(raw.length < 340_000, `${id} ${raw.length}`); const B = body(id); assert.equal(B.id, id); assert.ok(B.n < 22_000 && B.t < 42_000 && B.tall > 12 && B.tall < 16.5, id);
    const kinds = B.parts.map((p: any) => p.n.replace(/\d.*/, '')); for (const need of ['legs', 'shoe', 'arm', 'head']) assert.ok(kinds.includes(need), `${id} ${need}`); assert.ok(kinds.some((k: string) => ['tee', 'kurta', 'shirt', 'hoodie'].includes(k)), id);
    assert.deepEqual(B.shapes.map((s: any) => s.n), ['open', 'round', 'wide', 'press', 'teeth', 'smile', 'sad', 'browsUp', 'browsDown', 'blinkL', 'blinkR', 'eyesWide']); for (const s of B.shapes) assert.ok(s.c > 20, `${id} ${s.n} moves nothing`);
    for (let i = 0; i < B.f.length; i++) if (B.f[i] >= B.n) assert.fail(id); for (let i = 0; i < B.p.length; i++) if (!Number.isFinite(B.p[i])) assert.fail(id); }
});
test('no movement breaks a body: feet, hands, joints, speed and the way round', () => { for (const id of PEOPLE) { const B = body(id); for (const m of Object.keys(F.MOVES)) assert.deepEqual(F.check(B, m), [], `${id}: ${m}`); } });
test('bones keep their length, also on the way from one movement to the next', () => {
  const B = body('longHair'), pairs = [['thigh_l', 'calf_l'], ['calf_r', 'foot_r'], ['upperarm_l', 'lowerarm_l'], ['lowerarm_r', 'hand_r'], ['neck_01', 'head']].map(p => p.map(b => F.BONES.indexOf(b))), L = F.plan(['Stand', 'Sit', 'Run', 'Circle dance', 'Turn around'], { each: 2 }); let was: any = null;
  for (let t = 0; t < L.secs + 1; t += 1 / 30) { const S = F.solve(B, F.atTime(L, t).pose); for (const [a, b] of pairs) assert.ok(Math.abs(len(S.X[a!], S.X[b!]) - len(B.J[a!], B.J[b!])) < 0.02); for (const x of S.X) assert.ok(x.every(Number.isFinite)); if (was) assert.ok(len(S.X[0], was.X[0]) < 2.2, `jump at ${t.toFixed(2)}`); was = S; }
});
test('nobody whirls: a turn goes the short way in and out, body and feet, also at the highest speed', () => {
  const B = body('longHair'), way = (S: any, b: string) => { const R = S.R[F.BONES.indexOf(b)]; return Math.atan2(R[2], R[8]) * 180 / Math.PI; }; for (const speed of [1, 1.6]) for (const l of [['Wave', 'Turn around'], ['Turn around', 'Sit'], ['Turn around', 'Walk', 'Nod']]) {
    const L = F.plan(l, { each: 2, speed }); let was: any = null; for (let t = 0; t < L.secs * 2; t += 1 / 60) { const S = F.solve(B, F.atTime(L, t).pose), now = ['pelvis', 'foot_l', 'foot_r'].map(b => way(S, b)); if (was) now.forEach((y, i) => { const d = Math.abs(((y - was[i]) % 360 + 540) % 360 - 180) * 60; assert.ok(d < (i ? 560 : 300), `${l} ${speed} at ${t.toFixed(2)}: ${d.toFixed(0)} degrees a second`); }); was = now; } }
  const a = F.poseOf('Turn around', 0); assert.deepEqual([a.yaw, ...a.feetYaw], [0, 0, 0]);
});
test('two people of any size: feet, joints, distance, and only two palms ever meet', () => {
  const some = ['longHair', 'turban', 'bangs', 'headscarf', 'bigCurls', 'buzzCut'].map(body); for (const A of some) for (const B of some) if (A !== B) for (const n of Object.keys(F.DUO)) assert.deepEqual(F.checkTwo(A, B, n, 30), [], `${A.id} and ${B.id}: ${n}`);
  const [A, B] = some, F2 = F.pair(A, B), names = Object.keys(F.DUO), hip = (S: any, at: number[]) => F.stood(S.X[0], at); for (let i = 0; i < names.length; i++) { const L = F.plan([names[i], names[(i + 3) % names.length]], { each: 2 }); let was: any = null; for (let t = 0; t < L.secs + .5; t += 1 / 30) { const q = F.atTimeTwo(L, F2, t, [A, B]), now = q.two.map((P: any, k: number) => hip(F.solve(k ? B : A, P), q.at[k])); assert.ok(len(now[0], now[1]) > 5, `${names[i]}: too near`); if (was) now.forEach((h: number[], k: number) => assert.ok(len(h, was[k]) < 1.2, `${names[i]}: a jump at ${t.toFixed(2)}`)); was = now; } }
});
test('build and height: the chosen body stays whole, dressed and on the ground, its head keeps its size, and shared movements still fit', () => {
  const some = ['longHair', 'turban', 'headscarf'].map(body), ends = [[-2, -2], [-2, 2], [2, -2], [2, 2]]; for (const B of some) { assert.equal(F.shaped(B, 0, 0), B); assert.equal(F.shaped(B, undefined, 'x'), B); const low = (b: any) => { let y = 9; for (let i = 1; i < b.p.length; i += 3) y = Math.min(y, b.p[i]); return y; }, was = B.p.slice(), J = JSON.stringify(B.J);
    for (const [b, h] of ends) { const Q = F.shaped(B, b, h), at = (n: string, X = Q) => X.J[F.BONES.indexOf(n)]; assert.ok(Q.p.every(Number.isFinite) && Math.abs(low(Q) - low(B)) < .03); assert.equal(Math.sign(Q.tall - B.tall), Math.sign(h!)); assert.ok(Math.abs(Q.tall / B.tall - 1) < .06); assert.equal(Math.sign(at('thigh_l')[0] / Q.leg - at('thigh_l', B)[0] / B.leg), Math.sign(b!));
      assert.ok(Math.abs(len(Q.tail[5], Q.J[5]) - len(B.tail[5], B.J[5])) < 1e-6 && Math.abs((Q.eyes[0][0] - Q.eyes[1][0]) - (B.eyes[0][0] - B.eyes[1][0])) < 1e-6); for (const m of Object.keys(F.MOVES)) assert.deepEqual(F.check(Q, m), [], `${B.id} ${b},${h}: ${m}`); for (const o of some) if (o !== B) for (const n of Object.keys(F.DUO)) assert.deepEqual(F.checkTwo(Q, o, n, 30), [], `${B.id} ${b},${h} and ${o.id}: ${n}`); }
    assert.deepEqual(B.p, was); assert.equal(JSON.stringify(B.J), J); }
  assert.deepEqual(F.shaped(some[0], 9, -9).J, F.shaped(some[0], 2, -2).J);
});
test('a place for today is offered first and never chosen by itself; its lights move softly', () => {
  const read = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8'), draw = readFileSync(new URL('assets/live/g_move.js', root), 'utf8'), live = read('../src/components/engines/LivePhoto.tsx'), page = read('../src/components/engines/live27/move.tsx');
  assert.match(page, /offer: \{ bg: \{ x: got\.place\.name/); assert.doesNotMatch(page, /start:/); assert.match(live, /\[q\.x, \.\.\.o\.options!\.filter/); assert.doesNotMatch(live, /real\?\.offer[^\n]*setV/);
  const places = draw.match(/K\('bg','Place',\[([^\]]+)\]/)![1]!.match(/\w+/g)!; assert.deepEqual(places, readFileSync(new URL('live27/move.py', root), 'utf8').match(/"movePlace"[^\n]*"options": \[([^\]]+)\]/)![1]!.match(/\w+/g)); for (const p of places.slice(5)) assert.ok(new RegExp(`\\n${p}\\(x,t,l`).test(draw), p); assert.ok(draw.includes('lit=[lamp(),lamp(),lamp()]'));
});
test('a made plan is the same every time, in whole rounds, at most eight, and the dances follow the beat', () => {
  const a = F.plan(['Wave', 'Nothing', 'Easy dance'], { each: 4, beat: 120 }); assert.deepEqual(a, F.plan(['Wave', 'Easy dance'], { each: 4, beat: 120 })); assert.equal(a.rows.length, 2); assert.ok(Math.abs(a.rows[1].s - 2) < 1e-9); const at = (speed: number) => F.plan(['Easy dance'], { beat: 120, speed }).rows[0].s; assert.ok(at(.5) > at(1) && at(1) > at(1.4) && at(1.6) >= F.MOVES['Easy dance'].s * .62 - 1e-9);
  for (const r of a.rows) assert.ok(Math.abs(r.d / r.s - Math.round(r.d / r.s)) < 1e-9); assert.equal(F.plan(Array(12).fill('Nod')).rows.length, 8);
});
const lips = (t: string) => F.sounds(t)?.filter((q: any) => q.m !== 'rest').map((q: any) => q.m);
test('lips from written words: Tamil, Hindi and English, letter by letter', () => {
  assert.deepEqual(lips('mama'), ['press', 'open', 'press', 'open']); assert.equal(lips('five')[0], 'teeth'); assert.equal(lips('you').at(-1), 'round');
  assert.deepEqual(lips('कमल').slice(0, 3), ['soft', 'press', 'soft']);            // no vowel sign: the unwritten a opens the mouth a little
  assert.ok(lips('பெண்').includes('wide') && lips('பெண்')[0] === 'press');          // the short e
  assert.ok(lips('வணக்கம்').at(-1) === 'press' && lips('नमस्ते').at(-1) === 'wide');  // a dead letter shuts the lips; a long e ends wide
  assert.equal(lips('بابا')[0], 'press'); assert.equal(lips('دوست')[1], 'round'); assert.deepEqual([lips('ᱟᱢ'), lips('ꯃꯥ')], [['open', 'press'], ['press', 'open']]);      // Urdu, Ol Chiki, Meetei Mayek
  assert.equal(F.sounds('Привет'), null); assert.equal(F.sounds(''), null);       // another script: only the loudness of a voice moves the mouth, and the page says so
  for (const w of ['Hello', 'வணக்கம்', 'नमस्ते', 'سلام', 'ᱡᱚᱦᱟᱨ', 'ꯈꯨꯔꯨꯝꯖꯔꯤ', '', '123']) assert.equal(P.lipsKnow(w), true, w); for (const w of ['Привет', '你好', 'สวัสดี']) { assert.equal(P.lipsKnow(w), false, w); assert.equal(F.sounds(w), null, w); }
});
test('the mouth shuts in silence and at the end, never leaves 0 to 1, and a voice opens it', () => {
  const s = F.sayTime('Hello, how are you today?'), m = F.mouthTrack('Hello, how are you today?', s); assert.ok(s > 1 && s < 4); assert.ok([...m].every(v => v >= 0 && v <= 1.0001)); assert.ok([...m.slice(-5)].every(v => v < 0.05)); assert.ok(Math.max(...m) > 0.5);
  const lv = Float32Array.from({ length: 120 }, (_, i) => (i > 40 && i < 80 ? 1 : 0)), v = F.mouthTrack('', 2, lv), open = (t: number) => { const q = F.mouthAt(v, t); return q.open + q.wide; }; assert.ok(open(1) > 0.5 && open(0.2) < 0.05 && open(1.8) < 0.05);
  let shut = 0; for (let t = 0; t < 60; t += 1 / 60) if (F.blinkAt(t, 0.37) > 0.5) shut++; assert.ok(shut > 30 && shut < 260);
});
test('the page shows only what the admin offers, and one movement always stays', () => {
  const all = Object.keys(F.MOVES); assert.deepEqual(Object.values(P.GROUPS).flat().sort(), [...all].sort()); assert.deepEqual(P.SCENES, F.SCENES); for (const [g, l] of Object.entries(P.GROUPS)) for (const m of l) assert.equal(F.MOVES[m].g, g);
  const names = (k: string) => readFileSync(new URL('user_app.py', root), 'utf8').match(new RegExp(k + ' = \\[([^\\]]+)\\]'))![1]!.match(/"([^"]+)"/g)!.map(x => x.slice(1, -1)); assert.deepEqual([names('AVATAR_DUO'), [...P.DUO]], [Object.keys(F.DUO), Object.keys(F.DUO)]); assert.deepEqual([P.secondOf(['a', 'b', 'c'], 'a', 'c'), P.secondOf(['a', 'b'], 'a', 'a'), P.secondOf(['a'], 'a', '')], ['c', 'b', '']);
  const server = readFileSync(new URL('user_app.py', root), 'utf8').match(/AVATAR_MOVES = \[([^\]]+)\]/)![1]!.match(/"([^"]+)"/g)!.map(s => s.slice(1, -1)); assert.deepEqual(server, all);
  assert.deepEqual(P.groupsOf(['Walk', 'Nod']), [['Calm', ['Nod']], ['On the move', ['Walk']]]); assert.deepEqual(P.scenesOf(['Walk', 'Nod']), []); assert.deepEqual(P.firstMoves(['Walk', 'Nod']), ['Walk']); assert.deepEqual(P.firstMoves(all), ['Stand', 'Wave', 'Smile', 'Joined hands']); assert.deepEqual(P.firstMoves([]), []);
  assert.deepEqual(P.without(['Nod'], 0), ['Nod']); assert.equal(P.withMove(Array(8).fill('Nod'), 'Run').length, 8); const words = readFileSync(new URL('../src/components/engines/live27/moveWords.ts', import.meta.url), 'utf8'); for (const m of all) assert.ok(words.includes(`'${m}'`) || words.includes(`${m}:`), m);
});
test('a recording becomes loudness on the phone; a silent one is refused; only four things reach the drawing page', () => {
  const v = P.lipsOf(Array.from({ length: 50 }, (_, i) => (i % 10 < 5 ? -50 : -12)))!; assert.equal(v.length, 180); assert.ok(Math.max(...v) === 1 && Math.min(...v) === 0); assert.equal(P.lipsOf(Array(40).fill(-60)), null); assert.equal(P.lipsOf([-10]), null); assert.equal(P.lipsOf(Array.from({ length: 900 }, (_, i) => (i % 9 ? -12 : -55)))!.length, 1200);
  assert.deepEqual(P.toPage({ who: 'bangs', moves: Array(9).fill('Nod'), line: '  a \n b ' }), { who: 'bangs', moves: Array(8).fill('Nod'), line: 'a b' }); assert.deepEqual(P.toPage({ who: 'bangs', moves: ['Clap together'], line: '', with: 'turban', own: null, go: 0 }), { who: 'bangs', moves: ['Clap together'], line: '', with: 'turban' });
  const page = readFileSync(new URL('../src/components/engines/live27/move.tsx', import.meta.url), 'utf8'); assert.deepEqual([...page.matchAll(/call(?:<\w+>)?\('(\w+)', '([^']+)'/g)].map(m => `${m[1]} ${m[2]}`), ['GET /me/avatar-maker/moves', 'GET /me/avatar', 'POST /me/avatar/used']); assert.doesNotMatch(page, /'PUT'|uploadMedia|asStorage|AsyncStorage/); assert.ok(page.includes('stillLow') && page.includes('.delete()'));      // it only asks what is offered; the recording is deleted with the page
});
test('the row and the page of moving people ask for every switch the server asks for, and a clip says itself how long it is', () => {
  const read = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8'), row = read('../src/components/engines/live27/move.tsx'), needs = /"avatarMove",[^\n]*?\[([^\]]+)\]/.exec(readFileSync(new URL('live27/move.py', root), 'utf8'))![1]!.match(/\w+/g)!;
  assert.deepEqual(/needs: \[([^\]]+)\]/.exec(row)![1]!.match(/\w+/g), needs); assert.equal(read('../src/screens/Engines.tsx').match(/useOn\(e\)/g)!.length, 2); assert.match(read('../src/components/engines/LivePhoto.tsx'), /m\.film \+ 25/);
});
test('the head of the own avatar speaks: round lips are narrower, wide ones wider, and no point leaves the head', async () => {
  const A: any = await import(new URL('assets/eye/face_fit.mjs', root).href), T = A.template(JSON.parse(readFileSync(new URL('assets/eye/head.json', root), 'utf8'))), w = (e: object) => { const p = A.moved(T.p, e); assert.ok(p.every(Number.isFinite)); return Math.abs(p[61 * 3] - p[291 * 3]); };
  assert.ok(w({ round: 1 }) < w({}) * .85 && w({ wide: 1 }) > w({}) * 1.06); const far = A.moved(T.p, { round: 1, wide: 1 }); for (const i of [10, 33, 263, 234, 454]) for (let k = 0; k < 3; k++) assert.ok(Math.abs(far[i * 3 + k] - A.moved(T.p, {})[i * 3 + k]) < 1e-6);
});
