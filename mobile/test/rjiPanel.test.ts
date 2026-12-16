// RAJI panel (#12, #15): each tab calls its route, hides behind its switch, asks before deleting, and is registered and linked.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const src = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
const panel = src('src/screens/RjiPanel.tsx');
const fn = (name: string) => { const a = panel.indexOf(`function ${name}(`); assert.ok(a >= 0, name); const b = panel.indexOf('\nfunction ', a + 1); return panel.slice(a, b < 0 ? undefined : b); };

test('each tab calls its route', () => {
  assert.match(fn('ActivityTab'), /'GET', '\/rji\/activity'/); assert.match(fn('ActivityTab'), /'GET', '\/rji\/export'/);
  assert.match(fn('MemoryTab'), /'GET', '\/rji\/memory'/); assert.match(fn('MemoryTab'), /'DELETE', `\/rji\/memory\/\$\{m\.id\}`/);
  assert.match(fn('HistoryTab'), /'GET', [`']\/rji\/conversations[?`']/);
  assert.match(fn('RemindersTab'), /'GET', '\/rji\/reminders'/); assert.match(fn('RemindersTab'), /'POST', '\/rji\/reminders'/); assert.match(fn('RemindersTab'), /'DELETE', `\/rji\/reminders\//);
  assert.match(fn('VoiceTab'), /'POST', '\/rji\/voice\/say'/); assert.match(fn('VoiceTab'), /<AudioPlayer/);
  assert.match(fn('PlanTab'), /'POST', '\/rji\/studio\/plan-edit'/);
});

test('each tab is gated by its switch', () => {
  assert.match(panel, /x\.cfg\.features as any\)\.rji === true/);
  assert.match(fn('RjiPanel'), /useFlag\('rji'\)[\s\S]*if \(!on\) return/);
  for (const [f, k] of [['MemoryTab', 'rji'], ['HistoryTab', 'rji'], ['VoiceTab', 'rjiVoice'], ['PlanTab', 'rjiEditor']])
    assert.match(fn(f), new RegExp(`useFlag\\('${k}'\\)[\\s\\S]*if \\(!on\\) return <Off />`));
});

test('deleting asks first with the in-app dialog, never Alert', () => {
  assert.match(panel, /import \{ confirm \} from '\.\.\/lib\/dialog'/); assert.doesNotMatch(panel, /\bAlert\b/);
  for (const f of ['MemoryTab', 'HistoryTab', 'RemindersTab']) {
    const b = fn(f); const ask = b.indexOf('await confirm('); const del = b.indexOf("'DELETE'");
    assert.ok(ask > 0 && ask < del, `${f} asks before DELETE`);
  }
  const all = fn('MemoryTab'); assert.ok(all.lastIndexOf('await confirm(') < all.lastIndexOf("'DELETE', '/rji/memory'"));
});

test('export shares the file', () => { assert.match(fn('ActivityTab'), /saveText\(json, 'loopvib-raji-data'/); });

test('registered in the navigator and linked from RAJI settings', () => {
  assert.match(src('src/screens/extras/index.ts'), /import \{ RjiPanel \} from '\.\.\/RjiPanel';\nObject\.assign\(ADDON_SCREENS, \{ RjiPanel \}\)/);
  assert.match(src('src/navigation/routes.ts'), /name: 'RjiPanel'/);
  assert.match(src('src/screens/RjiAi.tsx'), /navigation\.navigate\('RjiPanel'\)/);
});

test('every visible string has a key in the app strings pack', () => {
  const pack = JSON.parse(readFileSync(new URL('../../backend/app/i18n_packs/_app_strings.json', import.meta.url), 'utf8'));
  for (const [, k] of panel.matchAll(/\$t\('(app\.screens\.Rji\w+\.\w+)'/g)) assert.ok(k in pack, k);
});
