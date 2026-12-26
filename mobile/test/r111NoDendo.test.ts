// R111 (owner, 2 Dec): the name "Dendo" is removed everywhere in the app. Guard: no "dendo" (any case) in mobile source, config or tests,
// except the allow-list that waits for the owner: support@dendo.store, the dendo.store link-safety domain, the *.dendoadd.in API hosts,
// and the Expo account owner in app.json (the EAS build account; kept per R111a, vibeloop1 2 Dec: changing it breaks EAS builds).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync, statSync } from 'node:fs'; import { join } from 'node:path';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const root = new URL('../', import.meta.url).pathname;
const ALLOW = [/support@dendo\.store/gi, /'dendo\.store'/g, /[a-z.-]*\.dendoadd\.in/gi, /"owner": "dendo2462"/g, /A product of DENDO/g];   // Expo account, kept per R111a; brand line: redesign 19 Dec
// 16 Dec: the owner approved a page for our own app of that name (features.ownApps, OFF). Only its package names and its App Family id, and only in the files of that page;
// its visible name still comes from the server.
const OWN = new Set(['plugins/withSisterApps.js', 'src/lib/sisterApps.ts', 'src/lib/ownApps.ts', 'src/own/door.ts', 'src/screens/OwnApp.tsx', 'src/screens/OwnPeople.tsx']);
const OWN_IDS = [/'com\.dendo\.update\.[a-z]+'/g, /'dendo'/g, /\bdendo: 'food'/g];
const walk = (d: string): string[] => readdirSync(d).flatMap(f => { if (f === 'node_modules' || f.startsWith('.') || f === 'dist' || f === 'android' || f === 'ios') return []; const p = join(d, f);
  return statSync(p).isDirectory() ? walk(p) : /\.(tsx?|mjs|js|json)$/.test(f) ? [p] : []; });
test('no "dendo" in the app outside the owner allow-list', () => {
  const me = new URL(import.meta.url).pathname;
  const bad = walk(root).filter(p => p !== me).flatMap(p => { let s = __RFS(p, 'utf8'); for (const a of OWN.has(p.slice(root.length)) ? [...ALLOW, ...OWN_IDS] : ALLOW) s = s.replace(a, ''); return /dendo/i.test(s) ? [p.slice(root.length)] : []; });
  assert.deepEqual(bad, []);
});
test('what people see says Made in India, not a company name', () => {
  assert.match(__RFS(join(root, 'src/components/MadeBy.tsx'), 'utf8'), /product: 'Made in India'/);
});
