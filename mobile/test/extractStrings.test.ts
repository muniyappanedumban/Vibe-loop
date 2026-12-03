// R84 app translations: after scripts/extract-strings.mjs, every $t(key, "English") call keeps its English text, the key list in
// backend/app/i18n_packs/_app_strings.json says the same English for that key, and with no language pack the app shows English.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { untr } from './untr';
const SRC = path.join(import.meta.dirname, '..', 'src');
const walk = (d: string): string[] => fs.readdirSync(d, { withFileTypes: true }).flatMap(e => e.isDirectory() ? walk(path.join(d, e.name)) : e.name.endsWith('.tsx') ? [path.join(d, e.name)] : []);
const calls = walk(SRC).flatMap(f => [...fs.readFileSync(f, 'utf8').matchAll(/\$t\("([^"]+)", ("(?:[^"\\]|\\.)*")\)/g)].map(m => [m[1], JSON.parse(m[2]) as string, f] as const));
test('one key, one English text; the shared key list agrees', () => {
  const seen = new Map<string, string>();
  for (const [k, en] of calls) { const prev = seen.get(k); assert.ok(prev === undefined || prev === en, `${k}: "${prev}" vs "${en}"`); seen.set(k, en); }
  const p = path.join(import.meta.dirname, '..', '..', 'backend', 'app', 'i18n_packs', '_app_strings.json');
  if (calls.length) { const list = JSON.parse(fs.readFileSync(p, 'utf8')); for (const [k, en] of seen) assert.equal(list[k], en, k); }
});
test('the reader for tests turns $t calls back into the same English', () => {
  assert.equal(untr(`import { t as $t } from '../lib/config';\n<Btn title={$t("app.x.stay", "Stay")} /><Text>{$t("app.x.hi", "It's \\"fine\\"")}</Text>`), `<Btn title="Stay" /><Text>It's "fine"</Text>`);
});
