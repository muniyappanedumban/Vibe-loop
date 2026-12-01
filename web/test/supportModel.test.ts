import { test } from 'node:test';
import assert from 'node:assert/strict';
import { canReopen, canReply, statusLabel, ticketProblem, timeline } from '../src/supportModel.ts';
test('server limits are checked before sending', () => {
  assert.match(ticketProblem('Hi', 'Long enough text'), /subject/); assert.match(ticketProblem('Billing', 'short'), /what happened/); assert.equal(ticketProblem('Billing', 'My invoice shows the wrong GSTIN'), null);
});
test('statuses read in plain words; reply and reopen follow the server rules', () => {
  assert.equal(statusLabel('waiting'), 'Waiting for you'); assert.equal(statusLabel('actioned'), 'Resolved'); assert.equal(statusLabel('new_thing'), 'new thing');
  const t = (status: string) => ({ id: 'x', ticket: 'T1', status, category: 'ads_billing', at: 0, updatedAt: 0 });
  assert.equal(canReply(t('closed')), false); assert.equal(canReply(t('open')), true); assert.equal(canReply({ ...t('open'), mergedInto: 'VL-1' }), false); assert.equal(canReopen(t('actioned')), true); assert.equal(canReopen(t('open')), false);
});
test('one timeline, oldest first, internal notes never arrive (server drops them)', () => {
  const tl = timeline({ id: 'x', ticket: 'T1', status: 'open', category: 'ads_billing', at: 0, updatedAt: 0, updates: [{ at: 1, message: 'We got it.' }, { at: 5 }], conversation: [{ at: 3, from: 'user', text: 'Wrong GSTIN' }, { at: 4, from: 'staff', text: 'Fixed' }] });
  assert.deepEqual(tl.map(x => `${x.who}:${x.text}`), ['VibeLoop:We got it.', 'You:Wrong GSTIN', 'VibeLoop support:Fixed']);
});
