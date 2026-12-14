import { test } from 'node:test';
import assert from 'node:assert/strict';
import { step, canUndo, safe, optionNames, word, type Plan } from '../src/lib/rjiDoIt';

const plan: Plan = { kind: 'plan', say: 'x', do: { method: 'PATCH', path: '/me/hush-settings', body: { blockScreenshots: true } }, undo: { method: 'PATCH', path: '/me/hush-settings', body: { blockScreenshots: false } }, open: 'VibeControl' };

test('a plan for an owned setting route can be confirmed and undone', () => { assert.equal(step(plan), 'confirm'); assert.equal(canUndo(plan), true); });
test('a plan with no request opens the page; nothing is sent', () => { const p = { ...plan, do: null, undo: null }; assert.equal(step(p), 'open'); assert.equal(canUndo(p), false); });
test('a plan naming any other route is never sent', () => {
  for (const path of ['/wallet/pay', '/admin/config', '/me/hush-settings/../x', 'https://x.test/me/hush-settings']) {
    const p = { ...plan, do: { ...plan.do!, path } }; assert.equal(safe(p.do), false, path); assert.equal(step(p), 'open'); assert.equal(canUndo(p), false);
  }
  assert.equal(safe({ method: 'DELETE' as any, path: '/social-prefs', body: {} }), false);
});
test('same and blocked show no button; choose and unknown offer the settings page', () => {
  assert.equal(step({ kind: 'same', say: 'x' }), 'none'); assert.equal(step({ kind: 'blocked', say: 'x' }), 'none');
  assert.equal(step({ kind: 'choose', say: 'x', open: 'VibeControl', options: [{ id: 'a', name: 'A' }] }), 'open'); assert.equal(step({ kind: 'unknown', say: 'x' }), 'none');
  assert.deepEqual(optionNames({ kind: 'value', say: 'x', options: ['nobody', 'friends'] }), ['nobody', 'friends']);
  assert.deepEqual(optionNames({ kind: 'choose', say: 'x', options: [{ id: 'a', name: 'A' }] }), ['A']);
});
test('the changed line names the new value', () => { assert.equal(word(true), 'on'); assert.equal(word(false), 'off'); assert.equal(word('nobody'), 'nobody'); assert.equal(word(undefined), ''); });
