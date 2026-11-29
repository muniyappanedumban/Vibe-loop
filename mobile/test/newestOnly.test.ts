import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { newestOnly } from '../src/lib/newestOnly.ts';
const run = async (order: number[], fails: number[] = []) => { const t = newestOnly(); let shown = '', err = ''; const go: any[] = []; const ask = (q: string, i: number) => { const my = t.take(); return new Promise<string>((r, j) => { go[i] = () => (fails.includes(i) ? j(new Error(q)) : r(q)); }).then(x => { if (t.latest(my)) shown = x; }, e => { if (t.latest(my)) err = e.message; }); }; const all = ['a', 'ab', 'abc'].map(ask); for (const i of order) { go[i](); await new Promise(r => setImmediate(r)); } await Promise.all(all); return [shown, err]; };
for (const order of [[0, 1, 2], [2, 1, 0], [1, 2, 0], [2, 0, 1], [0, 2, 1], [1, 0, 2]]) test('answers in order ' + order + ': the newest search is shown', async () => assert.deepEqual(await run(order), ['abc', '']));
test('an earlier one that fails late shows no error; the newest one does', async () => { assert.deepEqual(await run([2, 0, 1], [0, 1]), ['abc', '']); assert.deepEqual(await run([0, 1, 2], [2]), ['', 'abc']); });
test('two screens do not share it', () => { const a = newestOnly(), b = newestOnly(); const x = a.take(); b.take(); b.take(); assert.equal(a.latest(x), true); });
for (const f of ['Channels', 'RegionalHoods']) test(f + ': every answer is asked whether it is the newest', () => { const s = readFileSync(new URL(`../src/chat/screens/${f}.tsx`, import.meta.url), 'utf8'); const gets = s.match(f === 'Channels' ? /`\/channels\$\{q\.trim/g : /`\/towns\/regional\?/g)!.length; assert.equal(gets, 2); assert.equal(s.match(/turn\.take\(\)/g)!.length, 2); assert.ok(s.match(/turn\.latest\(my\)/g)!.length >= 3); });
