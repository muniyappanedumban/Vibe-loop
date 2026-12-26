// vibeloop9, 3 Dec: holding a chat opened it, so "Move to Vault" and "move back" could not be reached. A Pressable around a card never gets the touch.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const root = new URL('../src', import.meta.url).pathname; const all: [string, string][] = [];
const walk = (d: string) => { for (const f of readdirSync(d)) { const p = join(d, f); if (statSync(p).isDirectory()) walk(p); else if (p.endsWith('.tsx')) all.push([p.slice(root.length + 1), __RFS(p, 'utf8')]); } }; walk(root);
const src = (f: string) => all.find(x => x[0] === f)![1];
test('the card gives the hold to its own button, in the chat list and in the vault', () => {
  assert.match(src('chat/ui.tsx'), /<PressScale onPress=\{onPress\} onLongPress=\{onLongPress\}/);
  assert.match(src('chat/screens/Chats.tsx'), /<CCard onPress=\{onPress\} onLongPress=\{onLong\}/); assert.match(src('chat/vault.tsx'), /<CCard key=\{c\.id\} onLongPress=\{saved\.includes/);
});
test('no hold is put on a Pressable whose first child is a card or row with its own tap', () => {
  const bad = all.flatMap(([f, s]) => [...s.matchAll(/<Pressable[^\n]*?onLongPress=[^\n]*?>\s*<(CCard|Card|CRow|Row|PressScale)\s[^\n]*?onPress=/g)].map(m => `${f}: ${m[0].slice(0, 60)}`));
  assert.deepEqual(bad, []);
});
test('a hold only opens the menu: it never archives by itself, and the vault choice needs the vault switch', () => {
  const s = src('chat/screens/Chats.tsx'); assert.match(s, /onLong=\{\(\) => setMenu\(c\)\}/); assert.match(s, /\{vaultOn \? <CChip icon="ghost"/);
});
