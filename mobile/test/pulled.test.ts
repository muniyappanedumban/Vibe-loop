import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { addLoader, pullScreen, reading } from '../src/lib/pulled';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (f: string) => __RFS(`src/${f}`, 'utf8');
test('a pull runs the loaders of that screen only, and waits for what they read (row 642)', async () => {
  const ran: string[] = []; let answer = () => {};
  const a = addLoader('a', { current: () => { ran.push('a'); reading(new Promise<void>(ok => { answer = ok; })).then(() => ran.push('a read')); } });
  const b = addLoader('b', { current: () => ran.push('b') });
  const p = pullScreen('a'); assert.deepEqual(ran, ['a']); answer(); await p; assert.deepEqual(ran, ['a', 'a read']);
  a(); b(); await pullScreen('a'); await pullScreen(undefined); assert.equal(ran.length, 2);
});
test('a failed pull says so, also when the screen swallows the error; a refusal is the screen’s to explain', async () => {
  const fails = (status: number) => addLoader('c', { current: () => { reading(Promise.reject({ status })).catch(() => {}); } });
  let off = fails(0); await assert.rejects(pullScreen('c')); off();
  off = fails(500); await assert.rejects(pullScreen('c')); off();
  off = fails(403); await pullScreen('c'); off();
});
test('both apps’ screens pull their loaders', () => {
  for (const f of ['components/UI.tsx', 'chat/ui.tsx']) assert.match(src(f), /pullScreen\(key\)/);
  assert.match(src('lib/api.ts'), /method === 'GET' \? reading\(p\)/);
});
