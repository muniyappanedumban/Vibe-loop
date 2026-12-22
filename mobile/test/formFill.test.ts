import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fillFor } from '../src/lib/formFill';
test('form questions get saved details, father before name', () => {
  const s = { name: 'Riya K', father: 'Kumar', pin: '625001', phone: '98xxxxxx10' };
  assert.deepEqual(fillFor("Applicant name\nFather's name\nPIN code\nMobile number\nBlood group", s).map(x => x.value), ['Riya K', 'Kumar', '625001', '98xxxxxx10', null]);
});
