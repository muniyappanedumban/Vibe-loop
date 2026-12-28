import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { plainError, refusal, withRef } from '../src/lib/plainError';
test('framework words become a plain sentence; real messages pass through', () => {
  assert.equal(plainError('Not Found'), "This isn't available right now.");
  assert.equal(plainError('Method Not Allowed'), "This can't be done here right now.");
  assert.equal(plainError('Not enabled'), "This isn't switched on right now.");
  assert.equal(plainError('Amount is above your limit'), 'Amount is above your limit');
});
test('a box the server could not take is named in plain words, never "Request failed (422)"', () => {
  const r = (...d: object[]) => refusal(422, d);
  assert.equal(r({ type: 'value_error', loc: ['body', 'options'], msg: 'Value error, Options must be different' }), 'Options must be different.');
  assert.equal(r({ type: 'missing', loc: ['body', 'dueDays'], msg: 'Field required' }), 'Please fill in "due days".');
  assert.equal(r({ type: 'string_too_long', loc: ['body', 'title'], msg: 'x', ctx: { max_length: 80 } }), 'Please write at most 80 letters in "title".');
  assert.equal(r({ type: 'int_parsing', loc: ['body', 'days'] }, { type: 'greater_than', loc: ['body', 'price'], ctx: { gt: 0 } }, { type: 'missing', loc: ['body', 'z'] }), 'Please write a number in "days". The number in "price" must be more than 0.');
  assert.equal(r({ type: 'enum', loc: ['body', 0], msg: "Input should be 'a'" }), 'Please check one of the boxes.');
  for (const s of [400, 404, 413, 422, 429, 500, 502]) assert.ok(!/\d{3}|Request failed|undefined/.test(refusal(s, undefined)), String(s));
  assert.equal(refusal(409, { message: 'Taken' }), 'Taken'); assert.equal(refusal(404, 'Not Found'), "This isn't available right now.");
});
test('the website says the same: its copy is the same file', () => {
  const r = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8'); assert.equal(r('../../web/src/plainError.ts'), r('../src/lib/plainError.ts')); assert.match(r('../../web/src/api.ts'), /const msg = refusal\(res\.status, d\);/);
});
test('a server fault carries the request number, a refusal does not', () => {
  assert.equal(withRef(500, 'Something went wrong on our side.', 'ab12cd34ef56'), 'Something went wrong on our side. Reference ab12cd34ef56.');
  assert.equal(withRef(400, 'Check what you entered.', 'ab12cd34ef56'), 'Check what you entered.'); assert.equal(withRef(503, 'Busy.', null), 'Busy.'); assert.equal(withRef(500, 'x', '<b>'), 'x');
});
