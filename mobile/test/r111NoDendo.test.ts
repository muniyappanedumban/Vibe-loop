// R111 (owner, 2 Dec): the name "Dendo" is removed everywhere in the app. Guard: no "dendo" (any case) in mobile source, config or tests,
// except the allow-list that waits for the owner: support@dendo.store, the dendo.store link-safety domain, the *.dendoadd.in API hosts,
// and the Expo account owner in app.json (changing it moves the build account: vibeloop1 / owner decide).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync, statSync } from 'node:fs'; import { join } from 'node:path';
const root = new URL('../', import.meta.url).pathname;
const ALLOW = [/support@dendo\.store/gi, /'dendo\.store'/g, /[a-z.-]*\.dendoadd\.in/gi, /"owner": "dendo2462"/g];
const walk = (d: string): string[] => readdirSync(d).flatMap(f => { if (f === 'node_modules' || f.startsWith('.') || f === 'dist' || f === 'android' || f === 'ios') return []; const p = join(d, f);
  return statSync(p).isDirectory() ? walk(p) : /\.(tsx?|mjs|js|json)$/.test(f) ? [p] : []; });
test('no "dendo" in the app outside the owner allow-list', () => {
  const me = new URL(import.meta.url).pathname;
  const bad = walk(root).filter(p => p !== me).flatMap(p => { let s = readFileSync(p, 'utf8'); for (const a of ALLOW) s = s.replace(a, ''); return /dendo/i.test(s) ? [p.slice(root.length)] : []; });
  assert.deepEqual(bad, []);
});
test('what people see says Made in India, not a company name', () => {
  assert.match(readFileSync(join(root, 'src/components/MadeBy.tsx'), 'utf8'), /product: 'Made in India'/);
});
