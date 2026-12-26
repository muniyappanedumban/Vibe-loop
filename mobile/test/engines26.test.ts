// The five engines of batch 1 (owner yes 26 Dec 2026; every one OFF): what they find, draw, throw and play is worked out in src/engines/core.ts, without a phone.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync } from 'node:fs';
import { aadhaarOk, beatIsEmpty, beatToken, beatWav, BOUNCE, bounceToken, cardOk, copyBeat, dropIn, findPrivate, gentle, hidePrivate, kolam, kolamToken, MOODS, newBeat, parseEngine, pulses, RATE, renderBeat, seeded, seedOf, simulate, step, STEPS, throwUp, TOUCHES, touchToken, TRACKS } from '../src/engines/core';

// Made-up numbers with a right check digit (none belongs to a person): the last digit is worked out here in a second way.
const luhn = (d: string) => { for (let x = 0; x < 10; x++) { const all = d + x; let s = 0; [...all].reverse().forEach((c, i) => { const n = +c * (i % 2 ? 2 : 1); s += n > 9 ? n - 9 : n; }); if (s % 10 === 0) return all; } return ''; };
const aad = (d: string) => { for (let x = 0; x < 10; x++) if (aadhaarOk(d + x)) return d + x; return ''; };
const A = aad('23456789012'), four = (d: string) => d.replace(/(\d{4})(?=\d)/g, '$1 ');
const kinds = (t: string) => findPrivate(t).map(f => f.kind).join();

test('a payment card is known by its start, its length and its check digit', () => {
  for (const c of [luhn('411111111111111'), luhn('555555555555444'), luhn('607432178900001'.slice(0, 15)), luhn('37828224631000'), luhn('3056930902590')]) { assert.ok(cardOk(c), c); assert.equal(cardOk(c.slice(0, -1) + (+c.slice(-1) + 1) % 10), false); }
  for (const no of ['1234567890123456', '0000000000000000', luhn('35693803564380'), luhn('86012304567890'), '98765432101234567']) assert.equal(cardOk(no), false, no);      // two of these are phone serial numbers, which end in the same kind of check digit
});
test('an Aadhaar number is known by its check digit: one wrong digit, or two that changed places, is not one', () => {
  assert.equal(A.length, 12); assert.ok(aadhaarOk(A)); let wrong = 0;
  for (let i = 0; i < 12; i++) for (let x = 0; x < 10; x++) if (+A[i] !== x && aadhaarOk(A.slice(0, i) + x + A.slice(i + 1))) wrong++;
  for (let i = 0; i < 11; i++) if (A[i] !== A[i + 1] && aadhaarOk(A.slice(0, i) + A[i + 1] + A[i] + A.slice(i + 2))) wrong++;
  assert.equal(wrong, 0); for (const no of ['123456789012', '012345678901', '222222222222', '2345']) assert.equal(aadhaarOk(no), false);
});
test('private numbers are found inside ordinary words, with the date behind a card, in our own digits, in any order', () => {
  const c = luhn('411111111111111');
  assert.equal(kinds(`my card ${four(c)} 12/27`), 'card'); assert.equal(kinds(`${c} 12/27 123`), 'card'); assert.equal(kinds(four(c).replace(/ /g, '-')), 'card');
  assert.equal(kinds(`Aadhaar: ${four(A)}`), 'aadhaar'); assert.equal(kinds(A), 'aadhaar'); assert.equal(kinds(four([...A].map(x => String.fromCharCode(0x0be6 + +x)).join(''))), 'aadhaar');
  assert.equal(kinds('PAN is ABCPK1234L ok'), 'pan'); assert.equal(kinds('abcpk1234l'), 'pan');
  for (const t of ['OTP 482913', 'Your OTP is 482913.', '482913 is your OTP', '482913 is your LoopVib verification code', 'otp: 482 913', 'one-time password - 4829', 'My UPI PIN is 4829', 'cvv 123', 'ஓடிபி 482913', 'otp... 482913', 'ओटीपी ४८२९१३ है']) assert.equal(kinds(t), 'code', t);
  assert.equal(kinds(`${four(A)} and OTP 482913`), 'aadhaar,code');
});
test('what people share on purpose is left alone', () => {
  for (const t of ['Call +91 98765 43210', '98765 43210', '91 98765 43210', '919876543210', 'call 98765 43210 or 98765 43211', 'pin code 600001', 'OTP not received. Call 1930', 'Never share your OTP with anyone. Helpline 1800123456', 'OTP will come in 10 min', 'UPI ref 234567890124', `UTR no: ${A}`, `Order ${A}`, 'https://example.com/pay/' + luhn('411111111111111'), 'GST 33ABCPK1234L1Z5', 'See you at 10:30 on 26-12-2026', '₹1,25,000', '', 'hello'])
    assert.equal(kinds(t), '', t);
  const nine = aad('91987654321'); assert.equal(kinds(four(nine)), 'aadhaar', 'written the way the card has it'); assert.equal(kinds(nine), '', 'this could be a phone number with 91 before it'); assert.equal(kinds(`UID ${A} ref`), 'aadhaar'); assert.equal(kinds(`paid the order, my aadhaar ${A}`), 'aadhaar'); assert.equal(kinds(`txn on card ${luhn('411111111111111')}`), 'card');
});
test('hiding keeps every other word, keeps the last four of a card or Aadhaar, and nothing of a code', () => {
  const c = four(luhn('411111111111111')); assert.equal(hidePrivate(`pay ${c} 12/27 now`), `pay •••• •••• •••• ${c.slice(-4)} 12/27 now`);
  assert.equal(hidePrivate('OTP 482913, thanks'), 'OTP ••••••, thanks'); assert.equal(hidePrivate('ABCPK1234L'), '••••••••4L'); assert.equal(hidePrivate('ஓடிபி ௪௮௨௯௧௩'), 'ஓடிபி ••••••');
  for (const t of ['hello', '', 'Call +91 98765 43210']) assert.equal(hidePrivate(t), t);
  assert.equal(findPrivate(hidePrivate(`${c} ${four(A)} ABCPK1234L OTP 482913`)).length, 0);
  const t0 = Date.now(); findPrivate('1 '.repeat(4000)); findPrivate('otp '.repeat(2000)); findPrivate('1234 5678 '.repeat(800)); assert.ok(Date.now() - t0 < 1500, 'a long message must not hold up the send button');
});

test('a touch or a sticker card is read only when it is exactly one of ours', () => {
  for (const k of Object.keys(TOUCHES) as (keyof typeof TOUCHES)[]) assert.deepEqual(parseEngine(touchToken(k)), { t: 'touch', k });
  for (const k of BOUNCE) assert.deepEqual(parseEngine(bounceToken(k, 99)), { t: 'bounce', k, n: 14 });
  for (const b of [...Object.values(MOODS), newBeat(160, seeded(5))]) assert.deepEqual(parseEngine(beatToken(b)), { t: 'beat', beat: b });
  for (const k of [{ seed: 4294967295, n: 10, style: 'mirror' as const, look: 5 }, { seed: 0, n: 4, style: 'one' as const, look: 0 }]) assert.deepEqual(parseEngine(kolamToken(k)), { t: 'kolam', ...k });
  for (const no of ['[[beat:59|88259224]]', '[[beat:161|88259224]]', '[[beat:100|00000000]]', '[[beat:100|8825922]]', '[[beat:100|8825922G]]', '[[kolam:4294967296|8|o0]]', '[[kolam:1|7|o0]]', '[[kolam:1|8|x0]]', '[[kolam:-1|8|o0]]', '[[touch:boom]]', '[[touch:constructor]]', '[[touch:toString]]', '[[bounce:ball|2]]', '[[bounce:ball|15]]', '[[bounce:car|5]]', ' [[touch:heart]]', '[[touch:heart]] hi', '', null, undefined]) assert.equal(parseEngine(no), null, String(no));
});
test('a touch never shakes the phone longer than two and a half seconds, and the light one keeps the rhythm', () => {
  for (const p of Object.values(TOUCHES)) {
    const sum = (x: readonly number[]) => x.reduce((a, b) => a + b, 0); assert.ok(sum(p) <= 2500 && p[0] === 0 && p.length % 2 === 0); const g = gentle(p), beats = pulses(p), soft = pulses(g);
    assert.deepEqual(soft.map(x => x.at), beats.map(x => x.at)); assert.ok(soft.every((x, i) => x.ms < beats[i].ms && x.ms >= 12));
  }
});
test('stickers stay in their box, come to rest, and jump again', () => {
  for (const seed of [1, 2, 3, 4]) for (const n of [3, 14]) {
    const w = 220, h = 150, rnd = seeded(seed), film = simulate(dropIn(n, w, rnd), w, h), last = film[film.length - 1];
    assert.ok(film.length <= 121); for (const pic of film) for (const b of pic) { assert.ok(b.x >= b.r - 0.01 && b.x <= w - b.r + 0.01 && b.y <= h - b.r + 0.01); assert.ok(Number.isFinite(b.x + b.y)); }
    assert.ok(last.every(b => b.y > 0), 'all of them have fallen in'); const top = Math.min(...last.map(b => b.y)); const up = simulate(throwUp(last, rnd), w, h); assert.ok(Math.min(...up.flat().map(b => b.y)) < top - 20);
  }
  const one = [{ x: 100, y: 100, vx: 0, vy: 0, r: 12 }]; const right = simulate(one, 220, 150, 0.2); assert.ok(right[right.length - 1][0].x > 180, 'a phone held at an angle: they roll to that side'); assert.equal(one[0].x, 100, 'the start is not changed');
  assert.equal(step([{ x: 50, y: 138, vx: 0, vy: 0, r: 12 }], 220, 150), false);
});

type P = [number, number]; const flip: Record<string, (p: P) => P> = { 'left and right': ([x, y]) => [1000 - x, y], 'top and bottom': ([x, y]) => [x, 1000 - y], 'a quarter turn': ([x, y]) => [1000 - y, x] };
/** Walks along every curve of a drawing: the points on it, and whether each curve is a true circle round one of the dots. */
const walk = (k: ReturnType<typeof kolam>): { on: P[]; ends: P[]; len: number[] } => {
  const on: P[] = [], ends: P[] = [], lens: number[] = [];
  for (const d of k.lines) { const m = /^M([\d.]+) ([\d.]+)/.exec(d)!; let x = +m[1], y = +m[2], len = 0; const all = [...d.matchAll(/A([\d.]+) [\d.]+ 0 ([01]) ([01]) ([\d.]+) ([\d.]+)/g)]; assert.ok(d.endsWith('Z')); assert.deepEqual([all[all.length - 1][4], all[all.length - 1][5]], [m[1], m[2]], 'it ends where it began');
    for (const a of all) { const X = +a[4], Y = +a[5], R = +a[1], q = Math.hypot(X - x, Y - y), h = Math.sqrt(Math.max(0, R * R - q * q / 4)), s = (a[2] === a[3] ? -1 : 1) * h / q, cx = (x + X) / 2 - s * (Y - y), cy = (y + Y) / 2 + s * (X - x); assert.ok(k.dots.some(([p, o]) => Math.hypot(p - cx, o - cy) < 1.5), 'round a dot');
      const t0 = Math.atan2(y - cy, x - cx); let turn = Math.atan2(Y - cy, X - cx) - t0; if (a[3] === '1' && turn < 0) turn += 2 * Math.PI; if (a[3] === '0' && turn > 0) turn -= 2 * Math.PI; len += R * Math.abs(turn); for (let i = 1; i < 4; i++) on.push([cx + R * Math.cos(t0 + turn * i / 4), cy + R * Math.sin(t0 + turn * i / 4)]); ends.push([X, Y]); x = X; y = Y; }
    lens.push(len); }
  return { on, ends, len: lens };
};
test('every kolam line is closed, runs in true circles round the dots, passes each point once, and looks the same from every side it should', () => {
  for (const style of ['one', 'mirror'] as const) for (const n of [4, 6, 8]) for (const seed of [1, 3, 8, 21]) {
    const k = kolam(seed, n, style), w = walk(k); assert.equal(k.dots.length, (n + 1) ** 2); assert.equal(w.ends.length, 2 * n * (n + 1)); assert.equal(new Set(w.ends.map(p => p.join())).size, w.ends.length, 'one line through each point');
    assert.ok(w.on.every(([x, y]) => x > 0 && x < 1000 && y > 0 && y < 1000), 'nothing is cut off at the edge'); w.len.forEach((l, i) => assert.ok(Math.abs(l - k.lens[i]) < l * 0.01, 'the length used to draw it stroke by stroke'));
    for (const [name, f] of Object.entries(flip)) if ((style === 'one') === (name === 'a quarter turn')) for (const p of w.on) { const [x, y] = f(p); assert.ok(w.on.some(([a, b]) => Math.hypot(a - x, b - y) < 1.5), `${style} ${n} ${seed}: ${name}`); }
  }
});
test('the one-line kolam is one line, the same seed draws the same kolam, and another seed another one', () => {
  for (const n of [6, 8, 10]) { const all = Array.from({ length: 60 }, (_, i) => kolam(i * 31, n)); assert.ok(all.every(k => k.lines.length === 1), String(n)); assert.ok(new Set(all.map(k => k.lines[0])).size >= (n === 6 ? 10 : 30), 'they differ'); }
  assert.equal(seedOf(' Meena '), seedOf('meena')); assert.equal(new Set(['Meena', 'Meera', 'மீனா', 'मीना', 'a', ''].map(seedOf)).size, 6); assert.ok(seedOf('மீனா') < 2 ** 32);
  assert.deepEqual(kolam(9, 8), kolam(9, 8)); assert.equal(kolam(1, 99).dots.length, 169); assert.equal(kolam(1, 1).dots.length, 25); assert.equal(kolam(2, 8, 'mirror', 300).size, 300); assert.ok(kolam(2, 8, 'mirror').lines.length > 1);
});

test('a beat becomes a sound file: right length, never too loud, no click where the loop starts again', () => {
  for (const b of Object.values(MOODS)) {
    assert.equal(b.grid.length, TRACKS.length); assert.ok(b.grid.every(r => r.length === STEPS)); const s = renderBeat(b); assert.equal(s.length, Math.round(RATE * 30 / b.bpm) * STEPS); assert.ok(s.every(v => Math.abs(v) <= 0.9501)); assert.ok(s.some(v => Math.abs(v) > 0.2));
    const w = beatWav(b, 2), v = new DataView(w.buffer); assert.equal(String.fromCharCode(...w.slice(0, 4)) + String.fromCharCode(...w.slice(8, 16)), 'RIFFWAVEfmt '); assert.equal(v.getUint32(4, true), w.length - 8); assert.equal(v.getUint32(40, true), w.length - 44); assert.equal(v.getUint32(24, true), RATE); assert.equal(w.length, 44 + s.length * 4);
  }
  const none = { bpm: 100, grid: TRACKS.map(() => Array(STEPS).fill(false)) }; assert.ok(beatIsEmpty(none)); assert.ok(renderBeat(none).every(x => x === 0)); assert.equal(beatIsEmpty(newBeat(100, seeded(1))), false);
  const c = copyBeat(MOODS.happy); c.grid[0][1] = true; assert.equal(MOODS.happy.grid[0][1], false, 'the ready-made beats are never changed'); assert.deepEqual(renderBeat(MOODS.calm), renderBeat(MOODS.calm));
  const flute = { bpm: 160, grid: [[], [], [], [false, false, false, false, false, false, false, true]].map(r => Array.from({ length: STEPS }, (_, i) => !!r[i])) }; const s = renderBeat(flute); assert.ok(Math.abs(s[0] - s[s.length - 1]) < 0.1, 'the last note rings on into the first beat');
});

// ---------------------------------------------------------------- how the engines sit in the app
const src = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8'), FILES = readdirSync(new URL('../src/engines', import.meta.url));
test('each page opens only with its own switch, from the Me page too', () => {
  const app = src('App.tsx'), gate = src('src/lib/meGate.ts'), me = src('src/screens/MeSections.tsx');
  for (const [page, key, row] of [['KolamMaker', 'kolamMaker', 1], ['BeatMaker', 'beatMaker', 1], ['GameMaker', 'gameMaker', 1], ['StreetIssues', 'streetIssues', 1], ['TownWall', 'townWall', 1], ['FairDraw', 'fairDraw', 0]] as [string, string, number][]) { assert.ok(app.includes(`${page}: needs('${key}', ${page})`), page); assert.ok(gate.includes(`['${page}', '${key}']`), page); if (row) assert.match(me, new RegExp(`route: '${page}'[^\\n]*needs: '${key}'`)); }
});
test('the phone and the server close the same card with the same switch', () => {
  const pairs = (s: string) => Object.fromEntries([...s.matchAll(/['"]?(touch|bounce|beat|kolam|game)['"]?: ['"](\w+)['"]/g)].map(m => [m[1], m[2]]));
  const phone = pairs(src('src/engines/Touch.tsx').match(/^const SWITCH = (.*)$/m)![1]), server = pairs(src('../backend/app/routes_chat.py').match(/^CARD_SWITCH = (.*)$/m)![1]);
  assert.deepEqual(phone, { touch: 'touchMessages', bounce: 'stickerBounce', beat: 'beatMaker', kolam: 'kolamMaker', game: 'gameMaker' }); assert.deepEqual(server, phone);
  const smart = src('src/chat/smart.tsx'), chats = src('src/chat/screens/Chats.tsx'); assert.match(smart, /return parseEngine\(text\)/); assert.match(smart, /<EngineCardView tk=\{tk\}/); assert.match(chats, /<EngineTray convId=\{id\} onSend=\{words => \{ setAttach\(false\); run\(\(\) => sendCard\(words\)\); \}\}/);
});
test('private numbers are looked for before a message, a caption, a comment and a post go out, and never sent anywhere to be checked', () => {
  assert.equal(src('src/chat/screens/Chats.tsx').match(/await guardWords\(txt\)/g)?.length, 3); assert.match(src('src/screens/Micro.tsx'), /await guardWords\(typed, \{ open: true \}\); if \(text === null\) return;/); assert.match(src('src/screens/Studio.tsx'), /await guardWords\(text, \{ open: audience === 'public', post: true \}\); if \(words === null\) return;/);
  for (const f of ['core.ts', 'guard.ts']) assert.doesNotMatch(src(`src/engines/${f}`), /fetch|api\b|AsyncStorage|console\./, f);
});
test('the phone vibrates only for the person who taps, and only if their own setting says so', () => {
  const all = FILES.map(f => src(`src/engines/${f}`)).join('\n'); const lines = all.split('\n').filter(l => /Vibration\.vibrate/.test(l)); assert.equal(lines.length, 1); assert.match(all, /buzzOffered/); assert.match(all, /useComfort/);
});
test('every word of the engines can be translated, and RAJI is never called AI', () => {
  const list = JSON.parse(src('../backend/app/i18n_packs/_app_strings.json')), said: Record<string, string> = {}; let n = 0;      // the list itself is filled before each push
  for (const f of FILES) { const s = src(`src/engines/${f}`), k = s.match(/^const K = '([^']+)'/m)?.[1]; assert.doesNotMatch(s, ['Street.tsx', 'Mist.tsx', 'Stars.tsx'].includes(f) ? /RAJI AI/ : /RAJI AI|expo-location/, f); for (const m of s.matchAll(/(?<![\w$])\$t\(K \+ '(\w+)', '((?:[^'\\]|\\.)*)'/g)) { n++; const key = k + m[1], text = m[2].replace(/\\(.)/g, '$1'); assert.ok(k, f); assert.equal(said[key] ?? text, text, `${key}: two texts`); assert.equal(list[key] ?? text, text, `${key}: another text in the list`); said[key] = text; } assert.doesNotMatch(s, /<Text[^>]*>[A-Za-z][a-z]+ /, f); }
  assert.ok(n > 90, String(n));
});
