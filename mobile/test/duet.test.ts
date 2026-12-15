// RAJI Duet in a 1:1 Hush chat: hidden unless all three switches are on, asks only when both turned it on, and the posted message is labelled.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { duetShown, duetSub, duetCanAsk, duetPost, DUET_PRIVACY } from '../src/chat/duetRules.ts';

const all = { rji: true, rjiTools: true, rjiDuet: true };
test('shown only with rji, rjiTools and rjiDuet on, and only in a chat of two', () => {
  assert.equal(duetShown(all, { group: false }), true);
  for (const k of Object.keys(all)) assert.equal(duetShown({ ...all, [k]: false }, {}), false, k);
  assert.equal(duetShown(all, { group: true }), false); assert.equal(duetShown({ ...all, rjiGroupHelp: true }, { group: true }), true);
  assert.equal(duetSub({ you: false, other: false, active: false, group: true, canChange: false }, 'x'), 'The group’s owner or an admin can turn this on'); assert.equal(duetShown(null, {}), false); assert.equal(duetShown(all, null), false);
});
test('the line under the toggle says who is still to turn it on', () => {
  assert.match(duetSub(null, 'Meena'), /both of you/);
  assert.match(duetSub({ you: true, other: false, active: false }, 'Meena'), /Waiting for Meena/);
  assert.match(duetSub({ you: false, other: true, active: false }, 'Meena'), /Meena turned it on/);
  assert.equal(duetSub({ you: true, other: true, active: true }, 'Meena'), 'On for both of you');
});
test('asking needs both people, a real question and no request in flight', () => {
  const on = { you: true, other: true, active: true };
  assert.equal(duetCanAsk(on, 'Where to eat?', false), true);
  assert.equal(duetCanAsk({ ...on, active: false }, 'Where to eat?', false), false);
  assert.equal(duetCanAsk(on, ' a ', false), false); assert.equal(duetCanAsk(on, 'x'.repeat(601), false), false); assert.equal(duetCanAsk(on, 'Where?', true), false);
});
test('the chat message says it is AI-written and shows the question', () => {
  const m = duetPost('  Where to eat? ', ' Try the mess near the bus stand. ');
  assert.ok(m.startsWith('RAJI (AI-written)\n')); assert.match(m, /Asked: Where to eat\?\n\nTry the mess/);
  assert.match(DUET_PRIVACY, /does not read this chat/);
});
test('the chat screen mounts both controls once, and the controls check the switches themselves', () => {
  const chats = readFileSync(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8'); const duet = readFileSync(new URL('../src/chat/Duet.tsx', import.meta.url), 'utf8');
  assert.equal(chats.match(/<DuetToggle /g)?.length, 1); assert.equal(chats.match(/<DuetAsk /g)?.length, 1);
  assert.equal(duet.match(/duetShown\(x\.cfg\.features/g)?.length, 2); assert.match(duet, /if \(!on \|\| !st\?\.active\) return null/);
});
