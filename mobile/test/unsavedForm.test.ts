// UX lane 6 (owner 26 Dec, smoother everywhere): an in-page form asks before leaving only when it was changed after it opened.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { formChanged } from '../src/lib/unsavedRule';
test('a form is changed only after it differs from how it opened', () => {
  const was = { current: null as string | null };
  assert.equal(formChanged(was, null), false);
  assert.equal(formChanged(was, { name: '' }), false);          // just opened
  assert.equal(formChanged(was, { name: 'Ooty' }), true);       // typed
  assert.equal(formChanged(was, { name: '' }), false);          // typed back to how it opened
  assert.equal(formChanged(was, null), false);                  // closed (saved or cancelled)
  assert.equal(formChanged(was, { name: 'Kodai' }), false);     // a new form opens with its own start
  assert.equal(formChanged(was, undefined), false);
});
