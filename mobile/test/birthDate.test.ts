// R90: DD-MM-YYYY typed, ISO sent.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { birthProblem, toIsoBirth, maskBirth } from '../src/lib/birthDate.ts';
for (const v of ['12-04-1998', ' 29-02-2000 ', '31-12-1960']) test(`taken: ${v}`, () => assert.equal(birthProblem(v), null));
for (const v of ['', '1998-04-12', '12/04/1998', '1-4-1998', '29-02-2001', '01-13-1998', '10-00-1998', '31-04-1998', 'ab-cd-efgh']) test(`not taken: ${v}`, () => assert.ok(birthProblem(v)));
test('sent as ISO; masked while typing', () => { assert.equal(toIsoBirth('12-04-1998'), '1998-04-12'); assert.equal(toIsoBirth('31-04-1998'), null); assert.equal(maskBirth('12041998'), '12-04-1998'); assert.equal(maskBirth('1204'), '12-04'); assert.equal(maskBirth('12-04-19985'), '12-04-1998'); });
