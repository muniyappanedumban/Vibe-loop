import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { aiOn, shown, sureness } from '../src/aiModel.ts';
test('the AI section is OFF unless the switch is exactly true', () => {
  assert.equal(aiOn(undefined), false); assert.equal(aiOn({ 'adworks.ai': 1 }), false); assert.equal(aiOn({ 'adworks.ai': true }), true);
});
test('only well-formed suggestions, health first, unknown kinds last; nothing when the server says off', () => {
  const s = (kind: string, title = 't', explain = 'e') => ({ kind, title, explain });
  assert.deepEqual(shown({ enabled: true, items: [s('fraud'), s('mystery'), s('health'), s('budget', ''), { kind: 'audience' } as never] }).map(x => x.kind), ['health', 'fraud', 'mystery']);
  assert.deepEqual(shown({ enabled: false, items: [s('health')] }), []); assert.deepEqual(shown(null), []);
});
test('sureness in words, never a made-up score', () => {
  assert.equal(sureness(0.91), 'Fairly sure'); assert.equal(sureness(0.6), 'Somewhat sure'); assert.equal(sureness(0.2), 'A guess, check it'); assert.equal(sureness(null), null); assert.equal(sureness(NaN), null);
});
test('the web never applies a suggestion (no write calls in the AI screen)', () => {
  const src = readFileSync(new URL('../src/ai.tsx', import.meta.url), 'utf8');
  assert.doesNotMatch(src, /method:\s*'(POST|PUT|PATCH|DELETE)'/);
});
