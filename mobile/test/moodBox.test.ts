// Mood tokens in the text box (lib/moodBox through lib/mojiText toBox / fromBox): never the code, same length, back to the token.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { BOX_DIGITS, boxNumber, boxToken, moodFromBox, moodToBox, standIn, standInFor, tokToBox } from '../src/lib/moodBox';
import { deleteBefore, fromBox, mojiToText, setMoodBox, toBox } from '../src/lib/mojiText';
import { ICON_COUNT, ICON_IDS, MOOD_COUNT, MOOD_IDS, PATTERN_IDS, SHADE_IDS, tokenOf } from '../src/lib/moodSet';

const every = (): string[] => [...MOOD_IDS.map(id => [id, false] as const), ...ICON_IDS.map(id => [id, true] as const)]
  .flatMap(([id, icon]) => SHADE_IDS.flatMap(sh => PATTERN_IDS.map(p => tokenOf(id, sh, p, icon))));

test('one normal emoji stands in for each mood and each icon; 7 base-4 digits are enough', () => {
  for (const [ids, icon] of [[MOOD_IDS, false], [ICON_IDS, true]] as const) {
    assert.deepEqual(Object.keys(standInFor(icon)).sort(), [...ids].sort());
    for (const id of ids) { const e = standIn(icon, id); assert.equal([...e].length, 1, id); assert.ok(/^\p{Extended_Pictographic}$/u.test(e), id); }
  }
  assert.equal(new Set(MOOD_IDS.map(id => standIn(false, id))).size, MOOD_IDS.length);      // a different face for every mood
  assert.ok(4 ** BOX_DIGITS >= MOOD_COUNT + ICON_COUNT); assert.equal(MOOD_COUNT + ICON_COUNT, 12992);
});

test('round trip for all 5,376 mood emoji and 7,616 icons: same length, no code shown, the token comes back', () => {
  const all = every(); assert.equal(all.length, 12992); setMoodBox(true);
  const seen = new Set<number>();
  for (const tok of all) {
    const box = tokToBox(tok);
    assert.equal(box.length, tok.length, tok); assert.ok(!box.includes(':'), tok);
    assert.equal(moodFromBox(box), tok, tok); assert.equal(fromBox(toBox(tok)), tok, tok); assert.equal(toBox(tok), box, tok);
    const m = /^:(i_)?([a-z]+)-([a-z]+)-([a-z]+):$/.exec(tok)!; const n = boxNumber(!!m[1], m[2], m[3], m[4]);
    assert.equal(boxToken(n), tok); seen.add(n);
  }
  assert.equal(seen.size, 12992); assert.equal(boxToken(12992), null); assert.equal(boxToken(-1), null); assert.equal(boxNumber(false, 'nope', 'mango', 'dots'), -1);
});

test('half deleted becomes its normal emoji; two in a row; beside a drawn emoji; other text untouched', () => {
  setMoodBox(true);
  const joy = ':joy-mango-dots:', reply = ':i_reply-ocean-waves:'; const b = toBox(joy);
  assert.equal(fromBox(b.slice(0, -1)), standIn(false, 'joy'));                    // the last invisible part went
  assert.equal(fromBox(b.slice(0, 5)), standIn(false, 'joy'));                     // most of it went
  assert.equal(fromBox(`hi ${b.slice(0, -2)} there`), `hi ${standIn(false, 'joy')} there`);
  const two = `${joy}${reply}`; assert.equal(toBox(two).length, two.length); assert.equal(fromBox(toBox(two)), two);
  const drawn = mojiToText('bubble', 7, 'Cheer'); const mixed = `a ${drawn}${joy} ${reply}${drawn} b`;
  assert.equal(toBox(mixed).length, mixed.length); assert.equal(fromBox(toBox(mixed)), mixed);
  assert.equal(toBox('plain words, a:b-c:d'), 'plain words, a:b-c:d'); assert.equal(toBox(':joy-mango-nope:'), ':joy-mango-nope:');
  assert.equal(moodToBox('see you'), 'see you'); assert.equal(fromBox('see you'), 'see you');
  setMoodBox(false); assert.equal(toBox(joy), joy); assert.equal(fromBox(b), joy);    // the mood set off: a typed token stays as typed
  setMoodBox(true);
});

test('backspace right after a token removes all of it (only while tokens show as emoji)', () => {
  setMoodBox(true);
  const t = 'ok :joy-mango-dots:'; assert.deepEqual(deleteBefore(t, t.length), { text: 'ok ', cursor: 3 });
  assert.deepEqual(deleteBefore('ok :joy-mango-nope:', 19), { text: 'ok :joy-mango-nope', cursor: 18 });
  setMoodBox(false); assert.deepEqual(deleteBefore(t, t.length), { text: 'ok :joy-mango-dots', cursor: t.length - 1 });
  setMoodBox(true);
});
