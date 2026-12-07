import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { callLine, askAgainIn, isOld, helpLine, helpLost, stillOut } from '../src/lib/helpCall.ts';
const CALL = callLine(); const h = (alerted: any, sent: any) => ({ answer: 'need_help', alerted, sent });
test('every line sends the person to the phone, none says that somebody was alerted or knows', () => { for (const a of [0, 1, 3, null, -1, 1.5, '2']) for (const r of [undefined, null, 0, 1, 2, 3, -1, 0.5, '1', NaN]) { const s = helpLine(h(a, r)); assert.match(s, /112/); assert.doesNotMatch(s, /alerted|notified|knows|informed|reached/i); } });
test('0, some, all, unknown, nobody set', () => { assert.equal(helpLine(h(3, 0)), `Sent to 0 of 3 so far. ${CALL}`); assert.match(helpLine(h(3, 1)), /^Sent to 1 of 3 so far\. Nobody may have seen it/); assert.match(helpLine(h(3, 3)), /^Sent to 3 of 3 so far\. Nobody may have seen it/); assert.match(helpLine(h(0, 0)), /^Nobody is set/); for (const r of [undefined, null, -1, 1.5, '1', NaN, true]) assert.match(helpLine(h(3, r)), /couldn’t be confirmed/); });
test('asked again for a call that counts, also when sent to all (the count can go back)', () => { assert.equal(stillOut([h(3, 0)]), true); assert.equal(stillOut([h(3, 2)]), true); assert.equal(stillOut([h(3, 3)]), true); for (const x of [{ ...h(3, 1), answeredAt: 1 }, h(0, 0), h(3, null), h(3, undefined), { ...h(3, 0), answer: 'ok' }]) assert.equal(stillOut([x]), false); assert.equal(stillOut(null), false); assert.equal(stillOut([h(3, 3), h(2, 1)]), true); });
test('no answer to the call: never sent, and the phone', () => { for (const e of [null, new Error('x'), { status: 0 }, { status: 503, message: 'busy' }]) assert.equal(helpLost(e), `We couldn’t confirm that your call for help was sent. ${CALL}`); assert.equal(helpLost({ status: 409, message: 'Already answered.' }), `Already answered. ${CALL}`); });
test('the screen: nothing claims that helpers were alerted; refetched while open; a lost call stays on the page', () => {
  const s = readFileSync(new URL('../src/screens/extras/B17.tsx', import.meta.url), 'utf8'); assert.doesNotMatch(s, /HELPERS ALERTED|helpers were alerted/i); assert.match(s, /\{isOld\(c\) \? null : <Text[^>]*>\{helpLine\(c\)\}<\/Text>\}/); assert.match(s, /if \(!out\) return; let n = 0.*reload\(\); next\(\); \}, askAgainIn\(n\+\+\)\).*return \(\) => clearTimeout\(t\)/); assert.match(s, /lost\?\.id === c\.id && c\.answer !== 'need_help'/);
});
test('only a call of two days or more ago loses its line', () => { const n = 1e12; assert.equal(isOld({ answeredAt: n - 2 * 86_400_000 - 1 }, n), true); for (const a of [n, n - 86_400_000, n - 2 * 86_400_000, n + 1e9, null, undefined, NaN]) assert.equal(isOld({ answeredAt: a as any }, n), false); });
test('asked often at first, then seldom', () => { assert.equal(askAgainIn(0), 5000); assert.equal(askAgainIn(59), 5000); assert.equal(askAgainIn(60), 30000); assert.equal(askAgainIn(5000), 30000); });
test('when the server says nobody was told, the line says so and points to 112 at once', () => {
  assert.equal(helpLine({ answer: 'need_help', alerted: 2, sent: 0, nobodyTold: true }), 'No helper has been told. Call 112 now.');
  assert.doesNotMatch(helpLine({ answer: 'need_help', alerted: 2, sent: 0, nobodyTold: false }), /No helper has been told/);
});
