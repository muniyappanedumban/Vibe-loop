import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { aliasOf, canonicalTab, isTab } from '../src/lib/tabNames.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

const root = fileURLToPath(new URL('..', import.meta.url));
const read = (p: string) => __RFS(join(root, p), 'utf8');
test('old names map only when the server sends aliases', () => {
  assert.equal(aliasOf(undefined, 'Home'), 'Home');
  assert.equal(aliasOf({ Home: 'Today' }, 'Home'), 'Today');
  assert.equal(aliasOf({ Home: 'Today' }, 'PostDetail'), 'PostDetail');
  assert.equal(aliasOf({}, 'constructor'), 'constructor');
});
test('V2 home tabs count as Home and Chats', () => {
  assert.deepEqual(['Today', 'Inbox', 'Home', 'Explore', null].map(canonicalTab), ['Home', 'Chats', 'Home', 'Explore', null]);
});
const cfg = read('../backend/app/config_resolver.py');
const map: Record<string, string> = Object.fromEntries([...cfg.match(/NAV_V2_ALIAS = \{([^}]*)\}/)![1].matchAll(/"(\w+)": "(\w+)"/g)].map(m => [m[1], m[2]]));
test('every tab of today has a V2 tab, and the app has a component for each V2 tab', () => {
  const app = read('App.tsx'); const tabs = (n: string) => [...app.match(new RegExp(`const ${n}[^=]*= \\{([^}]*)\\}`))![1].matchAll(/(\w+)(?=[,:]|\s*$)/g)].map(m => m[1]);
  const all = [...tabs('SOCIAL_TABS'), ...tabs('CHAT_TABS')];
  const v2 = [...cfg.slice(cfg.indexOf('NAV_V2 = '), cfg.indexOf('NAV_V2_ALIAS')).matchAll(/\("(\w+)", "/g)].map(m => m[1]);
  assert.equal(v2.length, 10);
  for (const k of v2) assert.ok(all.includes(k), `no component for ${k}`);
  for (const k of ['Home', 'Explore', 'Create', 'Motion', 'Profile', 'Chats', 'Friends', 'Vibes', 'Towns', 'ChatMe']) assert.ok(v2.includes(map[k] ?? k), `${k} leads nowhere with V2 tabs`);
});
test('no screen jumps to a renamed tab by its bare name', () => {
  const bad: string[] = []; const names = Object.keys(map).join('|');
  const re = new RegExp(`screen: '(${names})'|(navigate|replace|push)\\('(${names})'`);
  const walk = (d: string) => { for (const e of readdirSync(join(root, d), { withFileTypes: true })) { const p = join(d, e.name); if (e.isDirectory()) walk(p); else if (/\.tsx?$/.test(p)) read(p).split('\n').forEach((l, i) => { if (re.test(l)) bad.push(`${p}:${i + 1}`); }); } };
  walk('src'); read('App.tsx').split('\n').forEach((l, i) => { if (re.test(l)) bad.push(`App.tsx:${i + 1}`); });
  assert.deepEqual(bad, []);
});
test('only own names are tabs', () => {
  const set = { Home: 1 };
  assert.equal(isTab(set, 'Home'), true);
  for (const k of ['constructor', 'toString', '__proto__', 'hasOwnProperty', 'PostDetail', '', null, undefined]) assert.equal(isTab(set, k), false);
  const app = read('App.tsx');
  assert.doesNotMatch(app.match(/^setNavigator.*$/m)![0], /_TABS\[/);
  assert.doesNotMatch(app.match(/<MenuHost .*$/m)![0], /_TABS\[/);
});
test('the vault tab counts as the vault screen it shows', () => {
  assert.equal(canonicalTab('VaultTab'), 'HushVault');
  const app = read('App.tsx');
  assert.match(app, /VaultTab: gate\('HushVault', HushVault\)/);   // and Screen Switches for HushVault cover the tab too
  assert.match(app.match(/^const trackRoute.*$/m)![0], /canonicalTab\(/);
});
// lib/quietRules.ts comes with fix/web-url-allowlist-dendo-80; until it is merged this is shown as skipped, not passed.
const quiet = join(root, 'src/lib/quietRules.ts');
test('nothing may cover the vault tab: its name is one the quiet rules know', { skip: !existsSync(quiet) && 'lib/quietRules.ts not merged yet' }, async () => {
  const { SENSITIVE } = await import(pathToFileURL(quiet).href);
  assert.ok(SENSITIVE.has(canonicalTab('VaultTab')));
});
