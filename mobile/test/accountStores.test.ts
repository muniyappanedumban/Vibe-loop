// Account switches in the middle of everything, with the real stores in their own process (test/real/run.mjs).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { readFileSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { moveTo, onEnter, onLeave, same, scope } from '../src/lib/accountScope.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('one account’s data never becomes another’s (real stores)', { timeout: 180_000 }, () => { const r = spawnSync(process.execPath, ['--no-warnings', fileURLToPath(new URL('./real/run.mjs', import.meta.url))], { encoding: 'utf8', timeout: 170_000 }); assert.equal(r.status, 0, (r.stdout.match(/^FAIL.*\n.*$/gm) ?? [r.stderr.slice(-800)]).join('\n')); assert.ok((r.stdout.match(/^PASS /gm) ?? []).length >= 36); });
test('scope: leaving runs before the change, and A → B → A is not the same', () => { const log: string[] = []; let id = 'x'; const off = onLeave(() => log.push('leave ' + id)); moveTo('A', () => { id = 'A'; }); const a = scope(); moveTo('A', () => { id = 'A2'; }); assert.ok(same(a)); moveTo('B', () => { id = 'B'; }); assert.ok(!same(a)); moveTo('A', () => { id = 'A'; }); assert.ok(!same(a)); assert.deepEqual(log, ['leave A2', 'leave B']); off(); moveTo(null, () => {}); assert.equal(log.length, 2); });
test('one store that throws doesn’t keep another’s data alive', () => { let ran = 0; moveTo('Y', () => {}); const a = onLeave(() => { throw new Error('x'); }), b = onLeave(() => { ran++; }); moveTo('Z', () => { ran += 10; }); a(); b(); assert.equal(ran, 11); });
test('from nobody to someone: nobody leaves, the new one is announced', () => { moveTo(null, () => {}); const got: string[] = []; const a = onLeave(() => got.push('left')), b = onEnter(id => got.push(id)); const s = scope(); moveTo('A', () => {}); assert.ok(!same(s)); moveTo('A', () => {}); assert.deepEqual(got, ['A']); moveTo('B', () => {}); moveTo(null, () => {}); assert.deepEqual(got, ['A', 'left', 'left']); a(); b(); });
test('the active account is set only through moveTo', () => { const root = fileURLToPath(new URL('../src', import.meta.url)); for (const f of (readdirSync(root, { recursive: true }) as string[]).filter(x => /\.tsx?$/.test(x))) for (const l of __RFS(root + '/' + f, 'utf8').split('\n')) if (/useSession\.setState\([^)]*activeId:|useSess\.setState\([^)]*activeId:/.test(l)) assert.match(l, /moveTo\(|const out = /, f); });
