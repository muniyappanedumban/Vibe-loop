// RAJI after sign-out (RAJI_GAPS row 33): nothing a person asked or got is written on the phone, so nothing can stay for the next person. Only the phone model's name and file mark are kept; they belong to the phone.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync } from 'node:fs'; import { join } from 'node:path';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = new URL('../src/', import.meta.url).pathname;
const files = ['lib', 'screens', 'components', 'calls'].flatMap(d => { try { return readdirSync(join(src, d)).filter(f => /^(rji|raji)/i.test(f) && /\.tsx?$/.test(f)).map(f => join(d, f)); } catch { return []; } });
test('RAJI writes nothing of a person on the phone', () => {
  assert.ok(files.length > 10, 'the RAJI files are found');
  const writes = files.flatMap(f => __RFS(join(src, f), 'utf8').split('\n').filter(l => /\b(setItem|setItemAsync|multiSet|writeAsStringAsync)\s*\(/.test(l)).map(l => `${f}: ${l.trim()}`));
  assert.equal(writes.length, 1, writes.join('\n')); assert.match(writes[0], /rjiLocal\.ts: .*JSON\.stringify\(\{ sha256: m\.sha256, name: m\.name \}\)/);
});
test('listening ends when the person signs out or changes account', () => { assert.match(__RFS(join(src, 'lib/rjiAlways.ts'), 'utf8'), /onLeave\(\(\) => \{ if \(running\) stopAlways\(\); \}\)/); });
