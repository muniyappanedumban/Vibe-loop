import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { onNeedsMe, toggleNote } from '../src/switchState.ts';
import { highImpact, typedOk } from '../src/noted.ts';
import { riskyChanges } from '../src/settingsDiff.ts';
const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');

test('UX 42: the person drawer and "Confirm it\'s you" use the one dialog; icon-only buttons have names', () => {
  assert.match(src('App.tsx'), /<Dialog backClassName="drawer-wrap"/); assert.match(src('StepUp.tsx'), /<Dialog backClassName="modal-back"/);
  assert.match(src('App.tsx'), /title="Remove" aria-label="Remove"/);
});

test('UX 43: every settings form shows was and now, Save stays one press', () => {
  assert.match(src('pages/ReviewSave.tsx'), /export function Changes/); const a = src('App.tsx');
  assert.ok((a.match(/<Changes was=/g) ?? []).length >= 3); assert.match(a, /onClick=\{e\.save\}>Save</);
});

test('UX 44: what stops working when a switch goes off, and what comes on with it', () => {
  const reg = [{ key: 'calls' }, { key: 'callRecord', dependsOn: ['calls'] }, { key: 'callNotes', dependsOn: ['callRecord'] }, { key: 'callFx', dependsOn: ['calls'] }];
  assert.deepEqual(onNeedsMe('calls', reg, k => k !== 'callFx'), ['callRecord', 'callNotes']);      // through others too; an off one is not named
  assert.deepEqual(onNeedsMe('callNotes', reg, () => true), []);
  assert.equal(toggleNote('Calls', false, [], ['Call recording']), 'Careful: Call recording needs Calls and stops working while it is off.');
  assert.match(toggleNote('Notes', true, ['Calls', 'Call recording'], []), /also turned on, because it needs Calls, Call recording/);
  assert.equal(toggleNote('Calls', true, [], ['x']), '');
});

test('UX 45: high-impact switches need their word; risky changes need a reason', () => {
  assert.ok(highImpact('money') && highImpact('protected') && highImpact('high')); assert.ok(!highImpact('normal') && !highImpact(undefined));
  assert.ok(typedOk(' save ', 'SAVE')); assert.ok(!typedOk('sav', 'SAVE')); assert.ok(!typedOk(null, 'SAVE'));
  const sens = (k: string) => (k === 'payouts' ? 'money' : 'normal');
  const r = riskyChanges({ features: { payouts: false, polls: false } }, { features: { payouts: true, polls: true }, limits: { platformFee: 0.1 } }, sens);
  assert.deepEqual(r.high, ['payouts']); assert.ok(r.risky.some(p => p.includes('platformFee'))); assert.ok(!r.risky.some(p => p.includes('polls')));
  assert.deepEqual(riskyChanges({ features: { polls: false } }, { features: { polls: true } }, sens), { risky: [], high: [] });
});
