import test from 'node:test'; import assert from 'node:assert/strict';
import { handStep, HANDS, noHand, swipeOf, type HandState, type Sign } from '../src/engines/gestureRules.ts';
import { eyeAddress, far, readSeen, staysInEye, tellCode, type Hand } from '../src/engines/eyeRules.ts';
const hand = (n: string, o: Partial<Hand> = {}): Hand => ({ t: 'hand', n, s: 0.8, x: 0.5, y: 0.5, w: 0.15, o: n === 'Open_Palm' ? 4 : 0, ...o });
const none: Hand = { t: 'hand', n: '', s: 0, x: 0, y: 0, w: 0, o: 0 };
/** Plays looks at 8 a second and collects what came of it. */
const play = (l: Hand[], from: HandState = noHand(), t0 = 1000, every = 125) => { let s = from; const acts: Sign[] = []; l.forEach((h, i) => { const r = handStep(s, h, t0 + i * every); s = r.s; if (r.act) acts.push(r.act); }); return { acts, s, end: t0 + l.length * every }; };

test('a sign counts after it was held, once, and again only after the hand let go', () => {
  assert.deepEqual(play(Array(5).fill(hand('Thumb_Up'))).acts, []);
  assert.deepEqual(play(Array(8).fill(hand('Thumb_Up'))).acts, ['up']);
  assert.deepEqual(play(Array(60).fill(hand('Thumb_Up'))).acts, ['up']);
  assert.deepEqual(play([...Array(8).fill(hand('Thumb_Up')), ...Array(10).fill(none), ...Array(8).fill(hand('Thumb_Up'))]).acts, ['up', 'up']);
});
test('one missed look does not break it, an unsure or far hand does nothing', () => {
  assert.deepEqual(play([...Array(3).fill(hand('Victory')), none, ...Array(5).fill(hand('Victory'))]).acts, ['two']);
  assert.deepEqual(play(Array(30).fill(hand('Victory', { s: 0.4 }))).acts, []);
  assert.deepEqual(play(Array(30).fill(hand('Victory', { w: 0.04 }))).acts, []);
});
test('an open hand moved quickly up or down turns the page; slowly, sideways or back and forth it does not', () => {
  const go = (ys: number[], xs?: number[]) => ys.map((y, i) => hand('Open_Palm', { y, x: xs?.[i] ?? 0.5 }));
  assert.deepEqual(play(go([0.75, 0.6, 0.42, 0.3])).acts, ['swipeUp']);
  assert.deepEqual(play(go([0.25, 0.4, 0.58, 0.72])).acts, ['swipeDown']);
  assert.deepEqual(play(go(Array.from({ length: 30 }, (_, i) => 0.8 - i * 0.02))).acts, []);
  assert.deepEqual(play(go([0.5, 0.5, 0.5, 0.5], [0.2, 0.4, 0.6, 0.8])).acts, []);
  assert.equal(swipeOf([[0, 0.7], [120, 0.4], [240, 0.6], [360, 0.3]].map(([at, y]) => ({ at: at!, y: y!, x: 0.5, w: 0.15 }))), null);
  // the hand goes back down to begin again: that is no page back
  assert.deepEqual(play([...go([0.75, 0.6, 0.42, 0.3]), ...go([0.4, 0.55, 0.7, 0.75])]).acts, ['swipeUp']);
});
test('a hand that stops after a move is a stop sign, one that is still moving is not', () => {
  assert.deepEqual(play(Array(8).fill(hand('Open_Palm'))).acts, ['palm']);
  const r = play(Array.from({ length: 12 }, (_, i) => hand('Open_Palm', { x: 0.2 + i * 0.05 }))); assert.deepEqual(r.acts, []);
});
test('only the signs that are switched on', () => {
  let s = noHand(); for (let i = 0; i < 20; i++) { const r = handStep(s, hand('Thumb_Up'), i * 125, { ...HANDS, signs: ['palm'] }); s = r.s; assert.equal(r.act, null); }
});
test('messages of the camera page are checked, words to it are data', () => {
  assert.deepEqual(readSeen('{"t":"load","a":5,"b":4}'), { t: 'load', a: 4, b: 4 }); assert.equal(readSeen('{"t":"load","a":5}'), null); assert.equal(readSeen('nothing'), null); assert.equal(readSeen({ t: 'ready' }), null);
  assert.deepEqual(readSeen('{"t":"no","why":"<b>"}'), { t: 'no', why: 'files' }); assert.equal(readSeen('{"t":"pose","p":[1,2]}'), null); assert.deepEqual(readSeen('{"t":"pose","p":[]}'), { t: 'pose', p: [] });
  assert.deepEqual(readSeen('{"t":"name","k":"birds","l":[["Myna",0.8],[3,4],["x","y"]]}'), { t: 'name', k: 'birds', photo: false, l: [['Myna', 0.8]] });
  assert.equal(readSeen('{"t":"hand","n":"Open_Palm","s":1,"x":null,"y":0,"w":0,"o":1}'), null);
  assert.ok(!tellCode({ t: 'want', k: '</script>\u2028' }).includes('</script>') && !tellCode({ t: 'want', k: '\u2028' }).includes('\u2028'));
  assert.equal(eyeAddress('https://a.b/', 'name', { back: true, kind: 'birds' }), 'https://a.b/eye?do=name&cam=back&kind=birds');
  assert.ok(staysInEye('https://a.b', 'https://a.b/eye?do=hand')); assert.ok(!staysInEye('https://a.b', 'https://a.b/me')); assert.ok(!staysInEye('https://a.b', 'https://a.b.evil/eye?')); assert.equal(far(1, 3), 33);
});
