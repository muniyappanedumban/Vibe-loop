// Send effects (owner 26 Dec, chatSendFx, OFF): ONE list of 37 in three groups; an effect plays once, only on a fresh message; a hidden one opens
// once; the wipe grid, the letters and the magic words follow their rules; the rain is capped; quotes are cut.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { readFileSync as readText } from 'node:fs';      // named so: these tests read $t calls and moodSet as written (the strings sweep would wrap plain file reads in untr)
import { askMagic, askRain, cellAt, chatQuake, clearedShare, excerpt, forgetOpened, fxClose, fxForget, fxShouldPlay, fxTrack, fxWords, isOpened, LETTER_MAX, lettersOf, fromRight, loadOpened, magicMatch, magicOnce, onMagic, onOpened, onQuake, onRain, onReplay, onShake, OPENED_MAX, openedHere, openedIds, openHushed, rainRoom, replayFx, shakeMsg, steady, wipe } from '../src/lib/sendFxRule';
import { EFFECTS, EFFECT_IDS, FX_GROUPS, FX_TEXT, HIDE_FX, ICONS, isHideFx, PHONE_RAIN_MAX, readToken } from '../src/lib/moodSet';

type M = { id: string; from: string; fx?: string };
const would = (m: M) => !!m.fx;
const L = (...ids: string[]): M[] => ids.map(x => { const [id, fx] = x.split(':'); return { id, from: id.startsWith('me') ? 'me' : 'them', fx }; });
test('opening a chat: only the newest unread message with an effect plays; the others and the read ones stay still', () => {
  fxForget();
  const list = L('a1:pop', 'a2', 'u1:slam', 'u2:ember', 'me1:pop', 'u3', 'u4:ripple', 'u5');
  fxTrack('c1', list, 'u1', would);
  assert.deepEqual(list.map(m => fxShouldPlay(m.id)), [false, false, false, false, false, false, true, false]);
  assert.equal(fxShouldPlay('u4'), false);                                          // drawn again: no replay
  fxForget(); fxTrack('c1', L('a1:pop', 'u1:slam', 'me1:pop'), 'u1', would);        // my own newer message is not "unread"
  assert.equal(fxShouldPlay('me1'), false); assert.equal(fxShouldPlay('u1'), true);
  fxForget(); fxTrack('c1', L('a1:pop', 'a2:slam'), null, would);                   // nothing unread: nothing plays
  assert.equal(fxShouldPlay('a1'), false); assert.equal(fxShouldPlay('a2'), false);
});
test('while the chat is open: what arrives or is sent plays once; a burst plays its newest; older pages, redraws and opening again never replay', () => {
  fxForget();
  const open = L('a1:pop', 'a2');
  fxTrack('c1', open, null, would);
  fxTrack('c1', [...open, ...L('n1:slam')], undefined, would);                        // arrived while open
  assert.equal(fxShouldPlay('n1'), true); assert.equal(fxShouldPlay('n1'), false);
  fxTrack('c1', [...open, ...L('n1:slam', 'me2:pop')], undefined, would);             // I sent one
  assert.equal(fxShouldPlay('me2'), true);
  fxTrack('c1', [...open, ...L('n1:slam', 'me2:pop', 'b1:pop', 'b2:ember', 'b3')], undefined, would);   // a burst after a reconnect
  assert.deepEqual(['b1', 'b2', 'b3'].map(fxShouldPlay), [false, true, false]);
  fxTrack('c1', [...L('o1:pop', 'o2:slam'), ...open, ...L('n1:slam', 'me2:pop', 'b1:pop', 'b2:ember', 'b3')], undefined, would);   // scrolled back: an older page
  assert.equal(fxShouldPlay('o1'), false); assert.equal(fxShouldPlay('o2'), false);
  const pend = [...open, ...L('me3:pop')]; fxTrack('c1', pend, undefined, would); fxShouldPlay('me3');
  fxTrack('c1', [...open, ...L('n9:ripple', 'me3:pop')], undefined, would);           // arrives above my message still waiting to go
  assert.equal(fxShouldPlay('n9'), true);
  fxClose('c1'); fxTrack('c1', [...open, ...L('n1:slam', 'n9:ripple', 'z1:pop')], null, would);   // opened again: nothing replays
  assert.equal(fxShouldPlay('z1'), false); assert.equal(fxShouldPlay('n1'), false);
  assert.equal(fxShouldPlay('peek-pop-1'), true); assert.equal(fxShouldPlay('peek-pop-1'), false);   // a preview or the magic stage: once
  assert.equal(fxShouldPlay(''), false);
});
test('magic words follow the same rule: the predicate decides what would play', () => {
  fxForget(); const magic = (m: M) => !!m.fx || m.id === 'w2';
  fxTrack('c2', L('w1', 'w2', 'w3'), 'w1', magic);
  assert.deepEqual(['w1', 'w2', 'w3'].map(fxShouldPlay), [false, true, false]);
});
test('"Play the effect again" reaches the bubble that holds the message', () => {
  const got: string[] = []; const off = onReplay(id => got.push(id)); replayFx('m7'); off(); replayFx('m8');
  assert.deepEqual(got, ['m7']);
});
test('opened stays opened: the newest 500 ids, read back before anything opened since, gone for another account', () => {
  forgetOpened(); openHushed('late');
  loadOpened(['old1', 'old2', 42, '', 'late', 'x'.repeat(81)]);
  assert.deepEqual(openedIds(), ['old1', 'old2', 'late']);
  assert.equal(openedHere('late'), true); assert.equal(openedHere('old1'), false);      // read back: opened, but not just now (no magic word replays)
  for (let k = 0; k < OPENED_MAX + 20; k++) openHushed(`h${k}`);
  assert.equal(openedIds().length, OPENED_MAX); assert.equal(isOpened('old1'), false); assert.equal(isOpened(`h${OPENED_MAX + 19}`), true);
  let n = 0; const off = onOpened(() => { n++; }); forgetOpened(); off();
  assert.equal(n, 1); assert.deepEqual(openedIds(), []); assert.equal(isOpened('late'), false);
});

test('ONE list of 37 effects in three groups; renamed ids, names, pictures and timings', () => {
  assert.equal(EFFECT_IDS.length, 37); assert.equal(new Set(EFFECT_IDS).size, 37);
  for (const f of ['ember', 'foggy', 'blink', 'drift', 'post', 'slam', 'pop', 'shake', 'ripple', 'paper_plane', 'scratch_ticket', 'drum_roll']) assert.ok((EFFECT_IDS as readonly string[]).includes(f), f);
  assert.ok(!(EFFECT_IDS as readonly string[]).includes('glow') && !(EFFECT_IDS as readonly string[]).includes('hush'));      // renamed before anything shipped
  assert.deepEqual(FX_GROUPS, ['arrive', 'play', 'hide']);
  assert.deepEqual([...HIDE_FX], ['foggy', 'scratch_ticket', 'two_thumbs', 'mirror_note', 'candle_read', 'ribbon_box']); assert.ok(isHideFx('foggy') && !isHideFx('ember') && !isHideFx(undefined));
  assert.equal(EFFECTS.blink.ms, 900 * 3); assert.equal(EFFECTS.ripple.ms, 1600 * 2); assert.equal(EFFECTS.ember.ms, 2200); assert.equal(EFFECTS.pop.rain, 34);
  const src = readText(new URL('../src/chat/SendFx.tsx', import.meta.url), 'utf8');
  for (const f of EFFECT_IDS) {
    const d = EFFECTS[f]; assert.ok(d.ms >= 500 && d.ms <= 3200 && d.rain <= 34, f);
    assert.ok(d.pic.startsWith(':') ? readToken(d.pic) && !readToken(d.pic)!.icon : Object.prototype.hasOwnProperty.call(ICONS, d.pic), `${f} picture`);
    assert.ok(src.includes(`$t('app.chat.SendFx.${f}', '${FX_TEXT[f][0]}')`), `${f} name`);                                          // the app says what the admin page says
    assert.ok(src.includes(`$t('app.chat.SendFx.${f}_hint', '${FX_TEXT[f][1]}')`), `${f} line`);
    assert.ok(!/\b(Glow|Hush)\b/.test(FX_TEXT[f][0]), f);                                                                          // never shown as an effect name
  }
  assert.ok(readToken(':hush-slate-plain:'));                            // the hidden label's picture
});

test('wipe and rub veils: the cell under the finger and its row neighbours clear; past the share the message opens', () => {
  assert.equal(cellAt(5, 5, 80, 30, 8, 3), 0); assert.equal(cellAt(79, 29, 80, 30, 8, 3), 23); assert.equal(cellAt(-1, 5, 80, 30, 8, 3), -1); assert.equal(cellAt(5, 5, 0, 30, 8, 3), -1);
  let c = Array(24).fill(false); c = wipe(c, 7, 8); assert.deepEqual(c.map((x, k) => (x ? k : -1)).filter(k => k >= 0), [6, 7]);      // never onto the next row
  c = wipe(c, -1, 8); assert.equal(clearedShare(c), 2 / 24); assert.equal(clearedShare([]), 0);
});

test('letters and words: tokens stay whole, lines kept, caps respected, steady numbers', () => {
  assert.deepEqual(fxWords('hi :joy-mango-dots:', 'letter'), [[[{ s: 'h', tok: false }, { s: 'i', tok: false }], [{ s: ':joy-mango-dots:', tok: true }]]]);
  assert.deepEqual(fxWords('one two\nthree', 'word')!.map(l => l.map(w => w[0].s)), [['one', 'two'], ['three']]);
  assert.equal(fxWords('x'.repeat(LETTER_MAX + 1), 'letter'), null); assert.equal(fxWords('a '.repeat(41), 'word'), null); assert.equal(fxWords('   ', 'letter'), null);
  assert.equal(steady(3), steady(3)); assert.ok(steady(3) >= 0 && steady(3) < 1);
  let q = 0; const off = onQuake(() => { q++; }); chatQuake(); off(); chatQuake(); assert.equal(q, 1);
});

test('magic words: whole words, any case, NFC, on rows with their effect on; once per message', () => {
  const rows = [{ phrase: 'Happy Birthday', lang: 'en', fx: 'rangoli_burst', on: true }, { phrase: 'congrats', lang: 'en', fx: 'pop', on: true }, { phrase: 'off one', lang: 'en', fx: 'pop', on: false }, { phrase: 'café', lang: 'any', fx: 'pop', on: true }, { phrase: 'வாழ்த்துக்கள்', lang: 'ta', fx: 'pop', on: true }];
  const on = ['rangoli_burst', 'pop'];
  assert.equal(magicMatch('HAPPY   birthday, Asha!', rows, on)?.fx, 'rangoli_burst');
  assert.equal(magicMatch('unhappy birthdays', rows, on), null);                                     // whole words only
  assert.equal(magicMatch('congratsss', rows, on), null); assert.equal(magicMatch('big congrats!', rows, on)?.phrase, 'congrats');
  assert.equal(magicMatch('this is the off one', rows, on), null);                                    // a row that is off
  assert.equal(magicMatch('happy birthday', rows, ['pop']), null);                                    // its effect is off
  assert.equal(magicMatch('cafe\u0301 tonight', rows, on)?.phrase, 'café');                          // NFC: e + accent is é
  assert.equal(magicMatch('இனிய வாழ்த்துக்கள்!', rows, on)?.lang, 'ta'); assert.equal(magicMatch('வாழ்த்துக்களை', rows, on), null);
  assert.equal(magicMatch(':party-bubblegum-confetti:', [{ phrase: 'party', lang: 'en', fx: 'pop', on: true }], on), null);   // tokens never match
  assert.equal(magicOnce('mm1'), true); assert.equal(magicOnce('mm1'), false); assert.equal(magicOnce(''), false);
  const got: string[] = []; const off = onMagic(h => got.push(h.fx)); askMagic({ id: 'a', fx: 'pop', phrase: 'congrats' }); off(); askMagic({ id: 'b', fx: 'pop', phrase: 'x' });
  assert.deepEqual(got, ['pop']);
});

test('a hidden message opens once on this phone; quote taps shake; rain asks reach the layer', () => {
  let n = 0; const off = onOpened(() => { n++; });
  assert.equal(isOpened('h1'), false); openHushed('h1'); openHushed('h1');
  assert.equal(isOpened('h1'), true); assert.equal(n, 1); off();
  const shook: string[] = []; const off2 = onShake(id => shook.push(id)); shakeMsg('q1'); off2(); shakeMsg('q2');
  assert.deepEqual(shook, ['q1']);
  const asks: number[] = []; const off3 = onRain(a => asks.push(a.n));
  askRain({ set: [':joy-mango-dots:'], mix: true, n: 20 }); askRain({ set: [], mix: true, n: 20 }); askRain({ set: [':joy-mango-dots:'], mix: false, n: 0 }); off3();
  assert.deepEqual(asks, [20]);
});

test('never more than 24 falling at once on the phone', () => {
  assert.equal(PHONE_RAIN_MAX, 24);
  assert.equal(rainRoom(34, 0, PHONE_RAIN_MAX), 24); assert.equal(rainRoom(20, 10, PHONE_RAIN_MAX), 14); assert.equal(rainRoom(20, 30, PHONE_RAIN_MAX), 0);
});

test('a quote keeps 140 characters at most and never cuts a token in half', () => {
  assert.equal(excerpt('short :joy-mango-dots:'), 'short :joy-mango-dots:');
  const long = 'word '.repeat(40); const e = excerpt(long); assert.ok(e.length <= 141 && e.endsWith('…'));
  const tok = 'a'.repeat(125) + ' :party-bubblegum-confetti: tail';
  const c = excerpt(tok); assert.ok(!/:[a-z_-]*…$/.test(c) && c.length <= 141, c);
  assert.equal(excerpt(''), '');
});

test('a letter effect never takes an Indian letter apart, and an Urdu word stays whole', () => {
  assert.deepEqual(lettersOf('நன்றி'), ['ந', 'ன்', 'றி']); assert.deepEqual(lettersOf('வணக்கம்'), ['வ', 'ண', 'க்', 'க', 'ம்']); assert.deepEqual(lettersOf('க்ஷமி'), ['க்ஷ', 'மி']); assert.deepEqual(lettersOf('ஸ்ரீ'), ['ஸ்ரீ']);
  assert.deepEqual(lettersOf('नमस्ते'), ['न', 'म', 'स्ते']); assert.deepEqual(lettersOf('क्षमा'), ['क्ष', 'मा']); assert.deepEqual(lettersOf('ధన్యవాదాలు'), ['ధ', 'న్య', 'వా', 'దా', 'లు']);
  assert.deepEqual(lettersOf('ಧನ್ಯ'), ['ಧ', 'ನ್ಯ']); assert.deepEqual(lettersOf('നന്ദി'), ['ന', 'ന്ദി']); assert.deepEqual(lettersOf('ਪੰਜਾਬੀ'), ['ਪੰ', 'ਜਾ', 'ਬੀ']); assert.deepEqual(lettersOf('রাত্রি'), ['রা', 'ত্রি']);
  assert.deepEqual(lettersOf('شکریہ'), ['شکریہ']); assert.ok(fromRight('شکریہ') && !fromRight('நன்றி'));
  assert.deepEqual(lettersOf('ok👍🏽🇮🇳👨‍👩‍👧'), ['o', 'k', '👍🏽', '🇮🇳', '👨‍👩‍👧']); assert.deepEqual(lettersOf('é'.normalize('NFD')), ['é'.normalize('NFD')]);
});
test('the rows of the chat list and of Channels take the hover of the mood set, on the web only', async () => {
  const { readFileSync } = await import('node:fs'); const r = (f: string) => readFileSync(new URL(`../src/chat/${f}`, import.meta.url), 'utf8');
  assert.match(r('SendFx.tsx'), /return WEB && on \? <View \{\.\.\.hover\('row'\)\}>/);
  for (const f of ['screens/Chats.tsx', 'screens/Channels.tsx']) assert.match(r(f), /<MoodRow>[\s\S]*<\/MoodRow>/, f);
});
