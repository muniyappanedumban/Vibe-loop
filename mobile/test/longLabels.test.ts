// Owner polish 19 Dec: Tamil and Hindi words are not cut off on buttons, tabs and chips (360 dp, large font).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (f: string) => __RFS(new URL('../src/' + f, import.meta.url), 'utf8');
test('shared one-line chip and button labels shrink to fit instead of cutting the word', () => {
  for (const f of ['components/UI.tsx', 'chat/ui.tsx']) for (const l of src(f).split('\n'))
    if (/<Text[^>]*numberOfLines=\{1\}/.test(l) && /label|title/.test(l) && !/ct\.h3/.test(l)) assert.ok(/adjustsFontSizeToFit/.test(l), `${f}: ${l.trim().slice(0, 90)}`);
});
test('Hush chip words in ta/hi fit one chip at 360 dp (shrunk to 75%: about 20 letters)', () => {
  const cl = src('chat/screens/ChatListSimple.tsx'); const K = 'app.chat.screens.ChatListSimple.';
  const used = [...cl.matchAll(/<CChip[^>]*\$t\(K \+ '(\w+)'/g)].map(m => K + m[1]);
  assert.ok(used.length >= 2);
  for (const lang of ['ta', 'hi']) {
    const p = JSON.parse(__RFS(new URL(`../../backend/app/i18n_packs/${lang}.json`, import.meta.url), 'utf8')); const all = { ...p.draft, ...p.strings };
    for (const k of used) assert.ok(!all[k] || [...all[k]].length <= 20, `${lang} ${k}: ${all[k]}`);
  }
});
test('a long button title of several words takes a second line before it is cut; short ones and single words stay on one line', async () => {
  const { titleLines } = await import('../src/lib/titleLines.ts');
  assert.equal(titleLines('Send Props'), 1); assert.equal(titleLines('Release gate'), 1); assert.equal(titleLines('Veröffentlichungsfreigabe'), 1);
  assert.equal(titleLines('Set notifications back to the start'), 2); assert.equal(titleLines('Chosen people', 10), 2); assert.equal(titleLines(undefined), 1);
});
