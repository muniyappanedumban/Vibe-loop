import { test } from 'node:test';
import assert from 'node:assert/strict';
import { resolveAuthor } from '../src/lib/authors.ts';
const sent = { u9: { id: 'u9', name: 'Asha', handle: '@asha', hue: 10 } };
test('an author missing from the creators list is taken from the post', () => assert.equal(resolveAuthor('u9', [], sent)?.name, 'Asha'));
test('the fuller creators entry wins when there is one', () => assert.equal((resolveAuthor('u9', [{ id: 'u9', name: 'Full' }], sent) as any).name, 'Full'));
test('older server without authors, and "me": nothing invented', () => { assert.equal(resolveAuthor('u9', [], undefined), undefined); assert.equal(resolveAuthor('me', [], sent), undefined); });
