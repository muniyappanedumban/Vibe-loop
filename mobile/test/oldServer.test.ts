import test from 'node:test';
import assert from 'node:assert/strict';
import { errCode } from '../src/lib/errCode';
test('errCode names the error and hides urls and emails', () => {
  const c = errCode(new TypeError("Cannot read property 'x' of undefined at https://api.example.com/a?t=1 for a@b.co"));
  assert.match(c, /^TypeError: Cannot read property 'x'/);
  assert.ok(!c.includes('example.com') && !c.includes('a@b.co'));
  assert.ok(errCode(null).startsWith('Error: '));
  assert.ok(errCode(new Error('y'.repeat(500))).length <= 'Error: '.length + 120);
});
