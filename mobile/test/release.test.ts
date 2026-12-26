import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { RELEASE_AS, RELEASE_SAYS, releasedAs } from '../src/lib/release.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const read = (f: string) => __RFS(new URL('../src/' + f, import.meta.url), 'utf8');
const pay = read('screens/Payouts.tsx'), gate = pay.slice(pay.indexOf('export function ReleaseGate'), pay.indexOf('export function Earnings'));
test('only what works is offered, and the sentence says who sees what', () => { assert.equal(RELEASE_AS, 'public'); assert.match(RELEASE_SAYS, /other people on LoopVib can find/); assert.ok(gate.includes('{RELEASE_SAYS}')); for (const f of ['screens/Payouts.tsx', 'screens/System.tsx']) assert.doesNotMatch(read(f), /'unlisted'|'supporters'|defaultVisibility/, f); assert.equal(gate.split('RELEASE_AS').length - 1, 3); });
test('an older release with another word isn’t shown as if it had been kept', () => { assert.equal(releasedAs('public'), 'Public'); for (const v of ['unlisted', 'supporters', '', null, undefined, 5]) assert.match(releasedAs(v), /never applied/); assert.ok(releasedAs('x'.repeat(99)).length < 90); });
test('no hook stands after the early return (rules of hooks)', () => { const i = gate.indexOf('if (!l) return <Screen>'); assert.ok(i > 0); assert.match(gate.slice(0, i), /useState\(false\)/); assert.doesNotMatch(gate.slice(i), /\buse[A-Z]\w*(<[^>]*>)?\(/); });
