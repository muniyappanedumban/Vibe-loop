import { test } from 'node:test';
import assert from 'node:assert/strict';
import { refusal } from '../src/refusal.ts';

test('a refusal is told in the server\'s own words', () => {
  assert.equal(refusal('Already approved', 409), 'Already approved');
  assert.equal(refusal({ code: 'not_ready', message: 'Their checks aren\'t complete any more' }, 409), 'Their checks aren\'t complete any more');
});
test('a list of plain texts stays as it is', () => assert.equal(refusal(['too short', 'no date'], 400), 'too short; no date'));
test('a field that does not fit is named', () => {
  assert.equal(refusal([{ loc: ['body', 'sendAt'], msg: 'Input should be a valid integer' }], 422), 'send at: Input should be a valid integer');
  assert.equal(refusal([{ loc: ['body'], msg: 'Value error, choose one' }], 422), 'choose one');
});
test('no words from the server: plain ones, with no code people must look up', () => {
  assert.equal(refusal(undefined, 403), 'Your account may not do this');
  assert.match(refusal(null, 503), /Try again/);
});

test('a file with bad rows says which rows', () => {
  assert.equal(refusal({ message: 'Nothing imported', errors: [{ row: 2, error: 'bad key' }] }, 400), 'Nothing imported: row 2, bad key');
  assert.equal(refusal({ message: 'Full', errors: [] }, 409), 'Full');
});
