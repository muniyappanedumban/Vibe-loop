import { test } from 'node:test';
import assert from 'node:assert/strict';
import { nextInTrap } from '../src/focusTrap.ts';

test('UX 42: Tab wraps inside a dialog and never leaves it', () => {
  assert.equal(nextInTrap(3, 2, false), 0);       // last → first
  assert.equal(nextInTrap(3, 0, true), 2);        // first, Shift+Tab → last
  assert.equal(nextInTrap(3, 1, false), null);    // the middle: the browser's own step
  assert.equal(nextInTrap(3, -1, false), 0);      // focus on the dialog itself
  assert.equal(nextInTrap(3, -1, true), 2);
  assert.equal(nextInTrap(0, -1, false), -1);     // nothing to focus: stay on the dialog
});
