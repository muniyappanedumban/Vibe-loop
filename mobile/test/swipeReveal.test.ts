// R72 Ring Log swipe: where a released drag settles. Half the action's width decides.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = readFileSync(new URL('../src/components/SwipeReveal.tsx', import.meta.url), 'utf8');
const W = Number(/REVEAL_W = (\d+)/.exec(src)![1]);
const settleAt = (dx: number, wasOpen: boolean) => { const x = (wasOpen ? -W : 0) + dx; return x < -W / 2 ? -W : 0; };
test('the rule in SwipeReveal.tsx is this one', () => assert.ok(src.includes('return x < -REVEAL_W / 2 ? -REVEAL_W : 0;')));
test('a short drag snaps back, a long one opens, a drag back closes', () => {
  assert.equal(settleAt(-20, false), 0); assert.equal(settleAt(-80, false), -W); assert.equal(settleAt(70, true), 0); assert.equal(settleAt(10, true), -W);
});
test('the Ring Log uses it only behind callLogSwipe, and the label only behind callMissedLabel', () => {
  const p = readFileSync(new URL('../src/chat/screens/Parity.tsx', import.meta.url), 'utf8');
  assert.ok(p.includes("features as any).callLogSwipe === true") && p.includes('swipeOn && r.peer ? <SwipeReveal'));
  assert.ok(p.includes("features as any).callMissedLabel === true") && p.includes("missedOn && r.status === 'missed'"));
});
test('slide to answer: past 70 % answers, the Answer button stays when the switch is OFF', () => {
  const t = readFileSync(new URL('../src/components/SwipeToAnswer.tsx', import.meta.url), 'utf8'); assert.ok(t.includes('dx >= (TRACK_W - KNOB) * 0.7'));
  const p = readFileSync(new URL('../src/chat/screens/Parity.tsx', import.meta.url), 'utf8');
  assert.ok(p.includes("state === 'incoming' && swipeAnswerOn ? <SwipeToAnswer") && /state === 'incoming' && !swipeAnswerOn \? (<Cap word=\{[^}]*\}>)?<Pressable/.test(p));   // the Answer button may carry its caption (calls part 2)
  assert.ok(p.includes('&& !reader && idle'), 'controls never hide for a screen reader'); assert.ok(p.includes("autoHideOn && Platform.OS !== 'web'"), 'never on the web: a mouse sends no touches');
});
