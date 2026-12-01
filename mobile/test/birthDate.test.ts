import { test } from 'node:test';
import assert from 'node:assert/strict';
import { birthProblem } from '../src/lib/birthDate.ts';
for (const v of ['1998-04-12', ' 2000-02-29 ', '1960-12-31']) test(`taken: ${v}`, () => assert.equal(birthProblem(v), null));
for (const v of ['', '12-04-1998', '1998/04/12', '1998-4-1', '2001-02-29', '1998-13-01', '1998-00-10', '1998-04-31', 'abcd-ef-gh']) test(`not taken: ${v}`, () => assert.ok(birthProblem(v)));
