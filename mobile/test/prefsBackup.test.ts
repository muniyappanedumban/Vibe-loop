// Curated 020: the settings backup holds settings only, reads a file strictly, and is OFF by default.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { cleanPrefs, joinMojis, joinThemes } from '../src/lib/prefsBackupRule.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const theme = (code: string) => ({ code, name: code, module: 'glow' as const });
const full = {
  app: 'vibeloop-settings', madeAt: 5, comfort: { text: 'xl', contrast: true, plain: true, buzz: 'off', motion: { social: 'off', chat: 'reduced' } }, modes: { social: 'dark', chat: 'system' }, keyboard: 'dark', design: 'aura',
  tabs: { order: ['Home', 'Flicks'], hidden: ['Flicks'] }, upload: '720p', wallpaper: 'preset:sea', themes: [theme('ABCD')], mojis: [3, 9],
};
test('a full backup comes back the same', () => assert.deepEqual(cleanPrefs(JSON.parse(JSON.stringify(full))), full));
test('nothing outside the list gets in: tokens, chats, keys, vault, account, personal photos', () => {
  const got = cleanPrefs({ ...full, token: 't', accounts: ['a'], chats: ['c'], secretKey: 'k', vault: {}, pin: '1', drafts: ['d'], wallpaper: 'personal:file:///me.jpg', tabs: { ...full.tabs, token: 't' } })!;
  assert.deepEqual(got, { ...full, wallpaper: null });
});
test('not a backup = null; damaged parts become the normal value', () => {
  for (const v of [null, 'x', [], {}, { ...full, madeAt: 'now' }, { ...full, app: 'vibeloop-hush' }, { ...full, app: undefined }]) assert.equal(cleanPrefs(v), null);
  assert.deepEqual(cleanPrefs({ app: 'vibeloop-settings', madeAt: 1, comfort: { text: 'huge' }, modes: { social: 'pink' }, keyboard: 1, design: '../x', tabs: { order: 'Home', hidden: ['<b>', 4] }, upload: '8k', wallpaper: 'http://x', themes: 'a', mojis: [0, 'x'] }),
    { app: 'vibeloop-settings', madeAt: 1, comfort: null, modes: null, keyboard: 'auto', design: null, tabs: { order: [], hidden: [] }, upload: null, wallpaper: null, themes: [], mojis: [] });
});
test('favourites are added, never taken away', () => {
  assert.deepEqual(joinMojis([1, 2], [2, 3]), [1, 2, 3]); assert.deepEqual(joinThemes([theme('AAAA')], [theme('AAAA'), theme('BBBB')]).map(t => t.code), ['AAAA', 'BBBB']);
  const many = Array.from({ length: 30 }, (_, i) => i + 1); assert.deepEqual(joinMojis(many, [99]), many);
});
test('OFF by default on the server', () => assert.match(__RFS(new URL('../../backend/app/config_resolver.py', import.meta.url), 'utf8'), /\["prefsBackup"\] = False/));
