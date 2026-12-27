// Handy answers (owner's yes, 26 Dec): every answer with example, edge and strange inputs, and answers whose result is known from a book or by hand.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync } from 'node:fs';
import { BOOK, SECTIONS, answer, first, handy, within } from '../src/handy/lib/index.ts'; import { faults } from '../src/handy/lib/check.ts'; import * as L from '../src/handy/lib/core.ts'; import { typedNum } from '../src/handy/lib/base.ts';
const read = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
const ask = (id: string, v: Record<string, unknown> = {}) => { const x = handy(id); assert.ok(x, id); const o = answer(x!, { ...first(x!), ...v }); return [o.big, o.sub, (o.l ?? []).join('; ')].join(' | '); };

test('every answer holds with any input, and every box changes something', () => {
  let runs = 0; const bad: string[] = [], still: string[] = []; for (const x of BOOK) { const r = faults(x); runs += r.runs; bad.push(...r.bad.map(b => `${x.id} ${b}`)); still.push(...r.still.map(b => `${x.id}: ${b}`)); }
  assert.deepEqual(bad, []); assert.deepEqual(still, []); assert.ok(runs > 8000, String(runs));
});
test('210 answers in 23 sections, each id once, and none of them is for staff', () => {
  assert.equal(new Set(BOOK.map(x => x.id)).size, BOOK.length); assert.equal(BOOK.length, 210); assert.deepEqual(BOOK.filter(x => x.how === 'staff'), []);
  for (const s of SECTIONS) if (s.id !== 'admin') assert.ok(BOOK.some(x => x.sec === s.id), s.id); for (const x of BOOK) assert.ok(SECTIONS.some(s => s.id === x.sec), x.id);
});
const KNOWN: [string, Record<string, unknown>, RegExp][] = [
  ['pay-what-a-loan-really-costs', { l: 10000, e: 888.49, m: 12, f: 0 }, /^12% a year|^12\.0/], ['set-amount-in-words', { x: 12345678 }, /^One crore twenty-three lakh forty-five thousand six hundred and seventy-eight/], ['set-amount-in-words', { x: 0 }, /^Zero/], ['set-amount-in-words', { x: 100000 }, /^One lakh \|/],
  ['work-75-attendance', { a: 52, h: 76, r: 75 }, /next 20/], ['work-75-attendance', { a: 90, h: 100, r: 75 }, /miss 20/], ['work-marks-you-still-need', { d: 61, w: 60, g: 70 }, /83\.5%/], ['play-fair-head-start', { a: 1600, b: 1200 }, /91%/], ['play-can-they-still-win', { l: 0, t: 10 }, /^50%/],
  ['family-what-do-i-call-them', { a: 'mother', b: 'elder brother' }, /^Mama/], ['family-what-do-i-call-them', { a: 'father', b: 'younger brother' }, /Chithappa.*Chacha/], ['set-same-word-other-script', { x: 'मदुरै', s: 'Tamil' }, /^மதுரை/], ['set-same-word-other-script', { x: 'மதுரை', s: 'Telugu' }, /^మతురై/],
  ['safe-three-of-five-friends', { s: 7, k: 'Friends 2, 3, 4' }, /Opened: 000007/], ['safe-three-of-five-friends', { s: 482913, k: 'Only friends 1 and 2' }, /Stays locked/], ['safe-where-a-link-really-goes', { u: 'https://www.sbi.co.in/x' }, /^sbi\.co\.in/], ['safe-where-a-link-really-goes', { u: 'http://sbi.co.in.evil.ru' }, /^evil\.ru.*Careful/],
  ['set-dark-at-dusk', { p: 'Chennai', m: 'Jun', t: '6:45 pm' }, /6:3\d pm/], ['set-dark-at-dusk', { p: 'Delhi', m: 'Dec', t: 'noon' }, /up 7:0\d am, down 5:2\d pm/], ['trip-shady-seat', { p: 'Chennai', m: 'Dec', h: '8:00 am', d: 'North' }, /left/], ['trip-shady-seat', { p: 'Chennai', m: 'Dec', h: '8:00 am', d: 'South' }, /right/], ['trip-shady-seat', { h: '11:00 pm' }, /Any seat/],
  ['pay-fewest-payments', { a: 'A 3000, B 0, C 0' }, /2 payments.*₹1,000/], ['pay-exact-change', { b: 367, g: 500, n: '50' }, /₹133 back.*1 × ₹100; 1 × ₹20; 1 × ₹10; 1 × ₹2; 1 × ₹1/], ['day-gap-filler', { m: 10, a: 'x 6, y 5, z 4' }, /10 of 10/], ['make-even-headline', { x: 'aa bb cc dd', k: 2 }, /2 even lines.*5 letters.*5/],
  ['call-data-for-this-call', { m: 60, q: 'Normal', l: 3000 }, /810 MB/], ['make-how-big-can-i-print-it', { w: 2480, h: 3508, u: 'The hand' }, /Up to A4/], ['ads-highest-price-for-a-lead', { e: 1000, c: 10, k: 50 }, /₹50/], ['biz-break-even-bell', { f: 3000, p: 100, s: 1 }, /Day 30/], ['play-match-timetable', { a: 'a,b,c,d' }, /3 rounds \| 6 games/],
  ['chat-good-apology', { x: 'I am sorry I forgot your birthday. Let me take you to dinner.' }, /^4 of 4/], ['work-study-pairs', {}, /2 pairs.*both help/], ['move-meet-half-way', { a: 'Chennai', b: 'Bengaluru' }, /km/],
];
test('answers that are known', () => { for (const [id, v, re] of KNOWN) assert.match(ask(id, v), re, id); });
test('what a person types stays inside its box', () => {
  const x = handy('work-75-attendance')!; const i = x.ins[0]; assert.equal(within(i, 1e12), i.max); assert.equal(within(i, 'abc'), i.def); const c = handy('make-how-big-can-i-print-it')!.ins[2]; assert.equal(within(c, 'nonsense'), c.opts![0]); assert.equal(String(within(handy('make-rhyme-finder')!.ins[0], 'x'.repeat(9999))).length, 2000);
});
test('the book never asks the network, the disk or the clock of the server, and names no machine', () => {
  for (const f of readdirSync(new URL('../src/handy/lib', import.meta.url))) { const s = read(`../src/handy/lib/${f}`).replace("import { num } from '../../lib/locale';", ''); assert.doesNotMatch(s, /fetch\(|call\(|AsyncStorage|from '\.\.\//, f); assert.doesNotMatch(s.replace(/^\/\/.*$/gm, ''), /\bAI\b|\bmodel\b|engine|algorithm/i, f); }
});

// ---- the rules behind the helps inside a page (src/handy/live)
const MIN = 60_000, HOUR = 3_600_000, DAY = 86_400_000, NOW = 1_800_000_000_000;
const talk = (...q: [string, string, number?, boolean?][]) => q.map(([from, text, ago = 0, note], i) => ({ id: 'm' + i, from, text, at: NOW - ago * MIN, note }));
test('a group agrees only when most of it said yes, and it is said once', () => {
  const ask = ['a', 'Shall we meet on Sunday at 5?', 50] as [string, string, number];
  assert.deepEqual(L.proposal(talk(ask, ['b', 'ok', 40], ['c', 'Yes!', 30]), 4), { id: 'm0', x: ask[1], yes: 2, no: 0, decided: true });
  assert.equal(L.proposal(talk(ask, ['b', 'ok', 40]), 4)!.decided, false); assert.equal(L.proposal(talk(ask, ['b', 'ok', 40], ['b', 'no, sorry', 20], ['c', 'fine', 10]), 4)!.decided, false);      // the newest word of each person counts
  assert.equal(L.proposal(talk(ask, ['b', 'ok', 40], ['c', 'ok', 30], ['a', 'Decided: Sunday at 5', 5]), 4), null); assert.equal(L.proposal(talk(['a', 'What time is it?', 5]), 4), null);
});
test('a new member without an answer is seen, an old one and an answered one are not', () => {
  const name = (id: string) => ({ n: 'Nila Kumar', o: 'Omar' } as Record<string, string>)[id], came = ['x', 'Nila joined', 60, true] as [string, string, number, boolean], hi = ['n', 'Hello everybody', 45] as [string, string, number];
  assert.deepEqual(L.newcomer(talk(['o', 'old talk', 90], came, hi), name, NOW, 20), { id: 'm2', from: 'n', name: 'Nila Kumar' });
  assert.equal(L.newcomer(talk(came, hi), name, NOW, 60), null); assert.equal(L.newcomer(talk(came, hi, ['o', 'Welcome!', 30]), name, NOW, 20), null); assert.equal(L.newcomer(talk(came, hi, ['me', 'Welcome!', 30]), name, NOW, 20), null); assert.equal(L.newcomer(talk(['o', 'old talk', 90], ['n', 'hi', 45]), name, NOW, 20), null);
});
test('RAJI: sums worked out again, how sure, and what may wait', () => {
  const s = (x: string) => L.sumsIn(x).map(y => [y.right, y.ok]); assert.deepEqual(s('That is 7 × 1,499 = 10,493.'), [[10493, true]]); assert.deepEqual(s('7 x ₹1,499 = ₹10,439'), [[10493, false]]); assert.deepEqual(s('18% of 1,499 is 269.82 and 5% of 200 = 11'), [[269.82, true], [10, false]]);
  assert.deepEqual(s('2 + 3 × 4 = 14, 10 − 4 − 3 = 3, 100 / 8 = 12.5, 5/40 = 12.5%'), [[14, true], [3, true], [12.5, true], [12.5, true]]); assert.deepEqual(s('1000 / 3 = 333.33'), [[333.33, true]]); assert.deepEqual(s('10 / 0 = 0'), []);
  assert.deepEqual(s('Meet on 26/12/2026 = Saturday, 2 × 5 lakh = 10 lakh, 200 × 5 = 10 lakh, room 3 = 4, 2 + 3 = 5 + 1 = 6, a24/7 = 3'), []);
  const day = (d: number) => NOW - d * DAY, help = (d: number | null) => ({ kind: 'help', at: d === null ? null : day(d) }), site = (d: number) => ({ kind: 'site', at: day(d) });
  assert.equal(L.sureOf([help(10)], true, NOW).step, 2); assert.equal(L.sureOf([site(10)], true, NOW).step, 1); assert.equal(L.sureOf([site(10), site(900)], true, NOW).step, 2); assert.equal(L.sureOf([site(900)], true, NOW).step, 0); assert.ok(L.sureOf([site(10), site(10)], false, NOW).step < 2); assert.equal(L.sureOf([help(null)], true, NOW).days, null); assert.deepEqual(L.sureOf([help(-3)], true, NOW).days, 0);
  assert.equal(L.mayWait('RjiAi', 'On a call'), true); assert.equal(L.mayWait('RjiShield', 'On a call'), false); assert.equal(L.mayWait('RjiTasks', 'On a call'), false); assert.equal(L.mayWait('SomethingNew', 'On a call'), false); assert.equal(L.mayWait('RjiAi', 'Free'), false);
  assert.equal(L.handNote('Not delivered', ' called the shop ', ''), 'Problem: Not delivered\nAlready tried: called the shop');
  assert.deepEqual(L.splitAsk('What time does the shop close and do they have rice? Also remind me at five'), ['What time does the shop close', 'do they have rice', 'remind me at five']); assert.equal(L.splitAsk('Tell me about rice and wheat').length, 1);
});
test('kinds of notices nobody opens, messages a day, and shares of a talk', () => {
  const came = Array.from({ length: 9 }, (_, i) => ({ kind: 'reaction', at: NOW - (i + 2) * DAY })); assert.equal(L.ignored(came, [], NOW), 'reaction'); assert.equal(L.ignored(came, [{ k: 'reaction', at: NOW - DAY }, { k: 'reaction', at: NOW }], NOW), null); assert.equal(L.ignored(came.slice(0, 7), [], NOW), null);
  assert.equal(L.perDay([1, 2, 3]), 0); assert.equal(Math.round(L.perDay(Array.from({ length: 25 }, (_, i) => NOW - i * HOUR))), 24);
  assert.equal(L.talkShare([['You', 50], ['Meena', 50]]).least, null); assert.equal(L.talkShare([['You', 90], ['Meena', 10]]).least, 'Meena'); assert.equal(L.talkShare([['You', 0], ['Meena', 0]]).all, 0);
  assert.equal(L.stillThere(179, 2, 2), false); assert.equal(L.stillThere(180, 2, 2), true); assert.equal(L.stillThere(999, 1, 2), false); assert.equal(L.stillThere(60, 2, 2, 60), true);
});
test('what comes later in a film stays folded; a wish or a time of the day does not', () => {
  assert.equal(L.partOf('Village life, Part 4'), 4); assert.equal(L.partOf('பாகம் 3 பாருங்க'), 3); assert.equal(L.partOf('a party of 5'), 0); assert.deepEqual(L.marksIn('see 2:45 and 1:02:03, call me 5:30 pm, 10:75'), [165, 3723]);
  const t = (x: string, at = 0, len = 0, part = 0) => L.tellsLater(x, at, len, part); assert.equal(t('she comes back at 2:45', 60, 300), true); assert.equal(t('she comes back at 2:45', 170, 300), false); assert.equal(t('she comes back at 2:45'), false); assert.equal(t('shop opens 9:30', 60, 300), false);
  assert.equal(t('In part 5 he dies', 0, 0, 4), true); assert.equal(t('waiting for part 5', 0, 0, 4), false); assert.equal(t('part 3 was better', 0, 0, 4), false); assert.equal(t('part 5 is here', 0, 0, 0), false); assert.equal(t('Spoiler: it was the uncle'), true); assert.equal(t('no spoilers please'), false);
});
test('only the change of a text travels, counted in whole signs like the server counts them', () => {
  const join = (a: string, c: { at: number; cut: number; put: string }) => { const s = [...a]; return [...s.slice(0, c.at), c.put, ...s.slice(c.at + c.cut)].join(''); };
  const q = ['', 'Meet at five 🙂 and bring the bag', 'Meet at six 🙂 and bring the bag', '🙂🙂 ஐந்து மணி', '🙂 ஐந்து மணிக்கு', 'aaaa', 'aaa', 'Meet']; for (const a of q) for (const b of q) { const c = L.signChange(a, b); assert.equal(join(a, c), b, `${a} > ${b}`); assert.equal(c.was, [...a].length); }
  assert.deepEqual(L.signChange('🙂 at five', '🙂 at six'), { at: 5, cut: 4, put: 'six', was: 9 });
  assert.match(read('../src/lib/drafts.ts'), /e\?\.status !== 422\) throw e; return put\(\{\}\)/); assert.match(read('../src/lib/drafts.ts'), /current\.version; sent\.current = null/);
});
test('a film size for the data that is left, and a thing that was forgotten', () => {
  const all = ['1080p', '240p', '720p', '480p']; assert.equal(L.rungFor('Full', all), null); assert.equal(L.rungFor('Good', all), '720p'); assert.equal(L.rungFor('Small', all), '480p'); assert.equal(L.rungFor('No video', all), '240p'); assert.equal(L.rungFor('Small', ['1080p', '720p']), '720p'); assert.equal(L.rungFor('Small', []), null);
  assert.equal(L.daysLeft(NOW + 9 * DAY, NOW), 9); assert.equal(L.daysLeft(NOW + HOUR, NOW), 1); assert.equal(L.daysLeft(NOW - 1, NOW), 0); assert.equal(L.dietFor(1400, 9, 40), 'Small'); assert.equal(L.dietFor(100, 9, 40), 'No video');
  const b = [['rice', 'oil', 'salt'], ['rice', 'oil'], ['rice', 'oil', 'tea'], ['soap']]; assert.equal(L.forgotten(b, ['rice']), 'oil'); assert.equal(L.forgotten(b, ['rice', 'oil']), null); assert.equal(L.forgotten(b.slice(0, 2), ['rice']), null); assert.equal(L.forgotten(b, ['soap']), null);
});
test('what the phone keeps is what it reads again', () => {
  const s = read('../src/handy/store.ts'), keys = /const EMPTY: St = \{ ([^\n]*) \};/.exec(s)![1].split(/, (?=\w+:)/).map(x => x.split(':')[0]); assert.ok(keys.length >= 11, keys.join()); for (const k of keys.filter(k => k !== 'who' && k !== 'at')) assert.ok(s.includes(`s?.${k}`), k);
});
test('an answer read ahead is used once, never after a change, and only from lists that change nothing', async () => {
  const E = await import('../src/lib/bootBundle.ts'); E.clear(); E.put('/lift', { a: 1 }, 'me'); assert.equal(E.wants('/lift', 'me'), true); assert.deepEqual(await E.takeAsync('/lift', 'me'), { hit: true, v: { a: 1 } }); assert.equal(E.wants('/lift', 'me'), false);
  E.fill({ '/status': 1 }, 'me'); E.put('/lift', 2, 'me'); E.put('/status', 9, 'me'); E.dropEarly(); assert.equal(E.wants('/lift', 'me'), false); assert.equal(E.take('/status', 'me').v, 1); E.put('/lift', 3, 'me', Date.now() - E.TTL_MS); assert.equal(E.wants('/lift', 'me'), false); E.clear();
  const s = read('../src/handy/live/speed.ts'), l = s.slice(s.indexOf('READS = new Set('), s.indexOf(']);')); for (const bad of ['/pay', 'wallet', 'upi', 'otp', 'conv', 'notif', '/feed', 'token', 'code']) assert.ok(!l.includes(bad), bad); assert.ok(!/:\w|\{|\?/.test(l), 'whole addresses only');
  const api = read('../src/lib/api.ts'); assert.match(api, /if \(method === 'GET'\) quick\.heard\(path\); else BB\.dropEarly\(\);/); assert.match(api, /method === 'GET' && e\?\.name !== 'AbortError' \? \(quick\.again\(asked\) \?\? onceMore\(asked, .{1,80}\)\) : null/);      // the read-ahead answer first, then one more try while online
});
test('a number typed by hand: thousands, a comma as a point, and no number', () => {
  assert.deepEqual(['1,000', '1,00,000', '12,34,567.5', '1,5', '2.50', '-3', '', ' ', 'abc', '1,2,3'].map(typedNum), [1000, 100000, 1234567.5, 1.5, 2.5, -3, null, null, null, null]);
});
test('switched off while the page is open: nothing loads for ever, and the answer is closed', () => {
  const s = read('../src/handy/Hub.tsx'); assert.match(s, /!main \? <LoadState empty/); assert.match(s, /main && part && it\) return <One/); assert.match(s, /loading=\{main && !got && !at\}/);
});
test('a word inside another word is no sign', () => {
  assert.equal(L.pressure('I know, we know him'), 0); assert.equal(L.pressure('Send now, do not tell anyone, last chance'), 3); assert.equal(L.pressure('Urgently! The police is here'), 2);
  assert.equal(L.heatOf('Whatever you like'), 0); assert.equal(L.heatOf('I hate this'), 40);
  assert.deepEqual(['Thanks a lot', 'It worked', 'It has not worked', "It didn't work", 'No thanks', 'Not solved yet', 'Network is slow'].map(L.thankful), [true, true, false, false, false, false, false]);
  assert.deepEqual([L.runs(['Lasts a long time', 'As long as you wash it cold', 'Not tight at all', 'I belong to the fans']), L.runs(['Too tight', 'Runs small', 'Good'])].map(r => [r.small, r.large]), [[0, 0], [2, 0]]);
});
test('who does the work is counted for each person, also when two have the same first name', () => { assert.match(read('../src/handy/live/Group.tsx'), /Object\.keys\(names\)\.map\(x => \[x, 0\]\)/); assert.equal(L.carries([['u1', 3], ['u2', 3]]).one, null); });
test('RAJI: a sentence is no question, and only what really does not fit is asked about', () => {
  assert.deepEqual(L.splitAsk('I am also tired today'), ['I am also tired today']); assert.deepEqual(L.splitAsk('What is 5% of 200? Thanks'), ['What is 5% of 200. Thanks']);
  assert.deepEqual(L.splitAsk('Is it open? My shop opens at six. What should I sell and how much?'), ['Is it open', 'My shop opens at six. What should I sell', 'how much']);
  assert.equal(L.clashes('I am vegetarian', 'eggplant curry'), false); assert.equal(L.clashes('I am vegetarian', 'an egg roll'), true); assert.equal(L.clashes('I am not vegetarian', 'chicken'), false); assert.equal(L.clashes('Allergic to nuts', 'nutrition plan'), false);
  assert.equal(L.clashes('Works on Sunday', 'What shall I post on Sunday'), false); assert.equal(L.clashes('Works on Sunday', 'Plan a picnic for Sunday'), true);
});
test('data that is left: the MB are shared out over the days they were meant for, so a day does not get more while they are used up', () => {
  assert.match(read('../src/handy/live/speed.ts'), /dietFor\(d\.mb, d\.days \?\? days, d\.min\)/); assert.match(read('../src/handy/live/DataLeft.tsx'), /days: n\.days/);
});
test('Glow by hand: day is no night, a train is no rain, a yes with "no problem", a phone number is no account', () => {
  const x = 'I am DONE with all of you!!!'; assert.deepEqual([12, 22, 1].map(h => L.nightWait(x, h)), [0, 7, 22]); assert.equal(L.nightHeat('an abandoned house'), 0);
  assert.match(ask('video-feeling-line', { a: 'The train came; we ate chocolate; you won\'t believe the badge' }), /^0 turns/); assert.match(ask('video-feeling-line', { a: 'It rained; we laughed' }), /^1 turn/);
  assert.deepEqual([L.agreed(['yes', 'No problem', 'not ok', "I can’t"], 5), L.agreed(['why not', 'sure'], 3)].map(r => [r.yes, r.no]), [[2, 2], [2, 0]]);
  assert.deepEqual(L.privateBits('my number is 919876543210').map(b => b.what), []); assert.deepEqual(L.privateBits('send it to 501002345678').map(b => b.what), ['an account number']);
  assert.match(ask('video-series-gap', { a: '90, 80', m: 70 }), /list ends there/); assert.match(ask('video-series-gap', { a: '20, 10', m: 70 }), /Already on the first day/); assert.match(ask('make-rhyme-finder', { w: 'light', d: 'light, night' }), /^night rhymes best/);
});
test('Hush, day and family by hand: hours over midnight and with am and pm, promises, a business is no bus, the hall comes first', () => {
  assert.match(ask('call-everybody-free', { a: '22-2; 11 pm - 1 am' }), /^12:00 am works for all \| 2 hours in common/); assert.match(ask('call-everybody-free', { a: '6-8 pm; 18-22' }), /^6:00 pm works for all \| 2 hours/); assert.match(ask('call-everybody-free', { a: 'nothing' }), /^Write the free hours/);
  assert.match(ask('chat-promise-keeper', { a: 'I’ll bring it; let me know when; ok' }), /^1 promise .*Bring it$/); assert.equal(L.apology('Sorry I forgot, I’ll fix it')[2][1], true);
  assert.match(ask('day-door-check', { a: 'business brunch, price list', r: 'Normal' }), /^Only keys/); assert.match(ask('raji-handover-note', { a: 'gave the OTP 447123' }), /Take out first/); assert.match(ask('raji-handover-note', {}), /No code or bank detail seen/); assert.match(ask('family-whose-turn-to-call', { a: 'You 9, Ravi 2' }), /^Your turn/); assert.match(ask('family-family-function-planner', { d: 75, g: 400 }), /^Do now: Book the hall/);
});
test('Care and money by hand: links, scripts, hours as people write them, names, change', () => {
  const g = (id: string, v: object) => ask(id, v);
  const link = (u: string) => g('safe-where-a-link-really-goes', { u });
  assert.match(link('https://loopvib.com.win-prize.top/login'), /^win-prize.top \| Careful/); assert.match(link('https://netbanking.hdfcbank.com/x'), /^hdfcbank.com \| This is the real/); assert.match(link('https://onlinesbi.sbi.bank.in'), /^sbi.bank.in \| This is the real/); assert.match(link('https://sbi.co.in@evil.top/a'), /^evil.top \| Careful: "sbi.co.in"/); assert.match(link('http://10.2.3.4/pay'), /^10.2.3.4 \| Careful/);
  assert.match(g('safe-ask-for-less', { p: 'Delivery', a: 'Full name, mobile number, address' }), /^Only what is needed/);
  const s = (x: string, to: string) => g('set-same-word-other-script', { x, s: to }).split(' |')[0];
  assert.equal(s('गंगा', 'Tamil'), 'கங்கா'); assert.equal(s('कृष्ण।', 'Tamil'), 'க்ருஷ்ண।'); assert.equal(s('தமிழ்', 'Gujarati'), 'તમિળ્'); assert.equal(s('मदुरै', 'Tamil'), 'மதுரை');
  assert.match(g('home-power-cut-planner', { d: 'Fan 70W, TV: 90 watts' }), /^Runs 4 h 47 min/); assert.match(g('home-will-the-washing-dry', { s: '4 pm', h: 85 }), /^Not before dark/);
  assert.match(g('home-neighbour-kind-time', { a: '10-1 pm, 20-9' }), /9:00 am is best/);
  assert.match(g('biz-staff-for-the-hour', { a: '10 am 8, 1 pm 42' }), /at 1:00 pm/); assert.match(g('biz-diary-without-holes', { a: '1-2 pm', o: '9 am - 5 pm' }), /9:00 am.*12:15 pm.*2:00 pm/);
  assert.match(g('ads-move-the-money', { a: 'A 200 0; B 100 0' }), /^Leave it as it is/); assert.match(g('ads-ad-and-page-match', { a: 'Sarees 20% off', b: 'Sarees 20 % off' }), /keeps the promise/);
  assert.match(g('pay-is-this-the-right-person', { a: 'Ravi Kumar', b: 'Ravi Kumari' }), /^Nearly the same/); assert.match(g('pay-is-this-the-right-person', { a: '', b: '' }), /^Type both/);
  assert.match(g('pay-exact-change', { b: 4, g: 10, n: '1' }), /3 pieces\..*3 × ₹2/); assert.match(g('pay-fewest-payments', { a: 'Asha 3,000, Ravi ₹0' }), /^1 payment \| Each one's share is ₹1,500/); assert.match(g('pay-plan-you-do-not-use', { a: 'Gym ₹1,200 1' }), /^₹14,400 a year/);
  assert.match(g('call-everybody-free', { a: '11-1 pm; 12-14' }), /^12:00 pm works for all \| 1 hour /);
});
test('Shop and work by hand: boxes, packs, addresses, seats, job offers, contracts, cricket extras', () => {
  assert.match(ask('shop-smallest-box', { a: '30x30x1' }), /^Box L/); assert.match(ask('shop-smallest-box', { a: '15x10x8' }), /^Box S/);
  assert.match(ask('shop-which-pack-is-cheaper', { a: '500 g 45, 1 kg 80' }), /^1000 g is cheapest/); assert.match(ask('shop-slow-shelf', { p: 400, k: 420 }), /^Leave the price/); assert.match(ask('shop-bargain-table', { p: 12, f: 11, o: 1, r: 1 }), /far too low/);
  assert.match(ask('move-address-doctor', { a: '42 Gandhi Street, near the school, Hosur 635109' }), /^5 of 5/); assert.match(ask('move-address-doctor', { a: '2nd left, near the school' }), /^1 of 5/);
  assert.match(ask('move-best-time-at-the-door', { a: '10n, 6 pm yes' }), /^Come at 6:00 pm/); assert.match(ask('move-best-time-at-the-door', { a: '10n, 11n' }), /^Not known/);
  assert.match(ask('trip-shady-seat', { h: '4:30 pm', d: 'South', m: 'Dec' }), /^Sit on the left/); assert.match(ask('trip-comfort-stops', { a: '200', l: 220 }), /Take a break before you start/); assert.match(ask('trip-slowest-walker-time', { k: 40, u: 3000 }), /Too long for one day/);
  assert.match(ask('work-fake-job-marks', { x: 'School fee collector, we pay 25000 a month' }), /^No bad signs/); assert.match(ask('work-fake-job-marks', { x: 'No registration fee. Helper, 700 per day' }), /^No bad signs/); assert.match(ask('work-fake-job-marks', {}), /^Very likely fake/);
  assert.match(ask('work-skills-you-lack', { a: 'Excel, Java', b: 'ms excel, javascript' }), /^1 of 2/); assert.match(ask('creator-contract-red-pen', { x: 'A non-exclusive right for 3 months.' }), /^Nothing marked/); assert.match(ask('creator-contract-red-pen', {}), /^4 lines|^3 lines/);
  assert.match(ask('play-live-commentator', { a: 'wd, 4, W' }), /^5 for 1.*0\.1  Wide.*0\.1.*0\.2/);
});
test('Sites by hand: a question block that cannot leave its place, and numbers like .5', () => {
  const o = ask('web-answer-block', { q: 'Open?', a: 'Yes </script><b>' }); assert.ok(!o.includes('<') && o.includes('\\u003c')); assert.match(ask('web-answer-block', { a: '' }), /^Write both first/);
  assert.match(ask('shop-can-i-carry-it', { a: 'Tea .5, Salt 1' }), /^1.5 kg/); assert.match(ask('pay-fewest-payments', { a: 'Asha Rs.400, Ravi 0' }), /₹200/);
});
