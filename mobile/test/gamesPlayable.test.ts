// vibeloop6 real-shot gaps (2 Dec): Emoji Mystery, Riddle Battle, Antakshari and Pallanguzhi must move forward with taps alone;
// Word Chain has its own screen; group/game screens open from a web link (check-nav guards the web list).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { wordsFor, CHAIN_WORDS, chains } from '../src/lib/games5/words.ts';
import { allowedWebTarget, webParams } from '../src/lib/webTarget.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (f: string) => __RFS(new URL('../src/screens/' + f, import.meta.url), 'utf8');
test('guessing games offer tap choices (answer always among them)', async () => {
  const s = src('Games5b.tsx'); assert.match(s, /choices\.map\(c => <Pressable/); assert.match(s, /onPress=\{\(\) => answer\(c\)\}/);
  const fn = s.slice(s.indexOf('export function pickChoices')); const body = fn.slice(0, fn.indexOf('\n}') + 2).replace('export function pickChoices(items: { a: string }[], i: number): string[]', 'function pickChoices(items, i)');
  const pick = new Function(body + '; return pickChoices;')();
  const items = ['a', 'b', 'c', 'd', 'e'].map(a => ({ a })); for (let i = 0; i < items.length; i++) { const c = pick(items, i); assert.ok(c.includes(items[i].a)); assert.equal(new Set(c).size, c.length); assert.ok(c.length >= 2); }
});
test('Antakshari can pass by tap and shows the next letter; Pallanguzhi has a tap-to-play move', () => {
  assert.match(src('Games5c.tsx'), /title=\{`Pass to Team/); assert.match(src('Games5c.tsx'), /Next letter \$\{need\}/); assert.match(src('Games5b.tsx'), /Play for me \(first open pit\)/);
});
test('Word Chain: own screen, always a word to tap for every letter that starts a listed word', () => {
  assert.match(src('../lib/gameRoutes.ts'), /wordchain: 'GameWordChain'/); assert.match(__RFS(new URL('../src/navigation/routes.ts', import.meta.url), 'utf8'), /'GameWordChain'/);
  for (const w of CHAIN_WORDS) { const next = wordsFor(w, [w]); for (const n of next) assert.ok(chains(w, n)); }
  assert.ok(wordsFor('', []).length === 3); assert.deepEqual(wordsFor('apple', ['eagle', 'earth']), ['engine']);
});
test('group and game screens open from a web link', () => {
  for (const n of ['PublicGroups', 'CreateTown', 'ChatGamesList', 'GameWordChain', 'HushGroupRoles', 'GroupAnniversary']) assert.equal(allowedWebTarget(n), n);
  assert.deepEqual(webParams('HushGroupRoles', k => (k === 'convId' ? 'cv_weekend' : null)), { convId: 'cv_weekend' }); assert.equal(webParams('GroupAnniversary', () => null), null);
});
