// Send effects (owner 26 Dec, chatSendFx, OFF): ONE list of 37 in three groups; an effect plays once, only on a fresh message; a hidden one opens
// once; the wipe grid, the letters and the magic words follow their rules; the rain is capped; quotes are cut.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { readFileSync as readText } from 'node:fs';      // named so: these tests read $t calls and moodSet as written (the strings sweep would wrap plain file reads in untr)
import { askMagic, askRain, cellAt, chatQuake, clearedShare, excerpt, FRESH_MS, fxForget, fxFresh, fxWords, isOpened, LETTER_MAX, magicMatch, magicOnce, onMagic, onOpened, onQuake, onRain, onShake, openHushed, rainRoom, shakeMsg, steady, wipe } from '../src/lib/sendFxRule';
import { EFFECTS, EFFECT_IDS, FX_GROUPS, FX_TEXT, HIDE_FX, ICONS, isHideFx, PHONE_RAIN_MAX, readToken } from '../src/lib/moodSet';

test('an effect plays once, on a message that just arrived; never again on scroll or redraw', () => {
  fxForget(); const now = 1_000_000;
  assert.equal(fxFresh('m1', now - 1000, now), true);
  assert.equal(fxFresh('m1', now - 1000, now), false);                   // drawn again: no replay
  assert.equal(fxFresh('m2', now - FRESH_MS - 1, now), false);           // an old message (opening the chat later)
  assert.equal(fxFresh('m2', now, now), false);                          // ...stays done for good
  assert.equal(fxFresh('m3', now + 5000, now), true);                    // the server's clock a little ahead
  assert.equal(fxFresh('', now, now), false);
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
