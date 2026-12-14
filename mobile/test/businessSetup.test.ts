import { test } from 'node:test';
import assert from 'node:assert/strict';
import { closedDays, empty, firstProblem, pageBody, problem } from '../src/lib/businessSetup';

test('closed days: dates only, once each, in order', () => {
  assert.deepEqual(closedDays('2027-01-26, 2026-12-25 2026-12-25'), ['2026-12-25', '2027-01-26']);
  assert.deepEqual(closedDays(''), []);
  assert.equal(closedDays('25-12-2026'), null); assert.equal(closedDays('2026-02-31'), null);
});
test('each step says what is missing; an existing business skips step one', () => {
  const f = empty();
  assert.equal(problem('name', f, false), 'name'); assert.equal(problem('name', { ...f, name: 'Chai Corner' }, false), 'email');
  assert.equal(problem('name', f, true), null);
  assert.equal(problem('page', { ...f, handle: 'Chai Corner' }, true), 'handle'); assert.equal(problem('page', { ...f, handle: 'chai.corner' }, true), null);
  assert.equal(problem('hours', { ...f, days: ['9-18', 'soon', '', '', '', '', ''] }, true), 'hours');
  assert.equal(problem('hours', { ...f, closed: 'friday' }, true), 'closed');
  assert.deepEqual(firstProblem({ ...f, handle: 'chai.corner' }, true), null);
  assert.deepEqual(firstProblem(f, false), { step: 'name', why: 'name' });
});
test('the page body: Call and Directions only with the number and address shown', () => {
  const f = { ...empty(), handle: 'chai.corner', about: ' Tea and snacks ', days: ['9-18', '', '', '', '', '', ''], closed: '2026-12-25', category: 'food', buttons: { message: true, call: true, directions: true }, showAddress: true };
  const b = pageBody(f);
  assert.deepEqual(b.buttons, { message: true, call: false, directions: true });
  assert.deepEqual(b.hours![0], { open: '09:00', close: '18:00' }); assert.equal(b.hours![1], null);
  assert.equal(b.about, 'Tea and snacks'); assert.deepEqual(b.closed, ['2026-12-25']); assert.equal(pageBody(empty()).hours, null);
});
