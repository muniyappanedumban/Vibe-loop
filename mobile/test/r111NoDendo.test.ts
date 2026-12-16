// R111 (owner, 2 Dec): the name "Dendo" is removed everywhere in the app. Guard: no "dendo" (any case) in mobile source, config or tests,
// except the allow-list that waits for the owner: support@dendo.store, the dendo.store link-safety domain, the *.dendoadd.in API hosts,
// and the Expo account owner in app.json (the EAS build account; kept per R111a, vibeloop1 2 Dec: changing it breaks EAS builds).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync, statSync } from 'node:fs'; import { join } from 'node:path';
const root = new URL('../', import.meta.url).pathname;
const ALLOW = [/support@dendo\.store/gi, /'dendo\.store'/g, /[a-z.-]*\.dendoadd\.in/gi, /"owner": "dendo2462"/g, /com\.dendo\.update\.(user|store|delivery)/g];   // Expo account, kept per R111a; the three Android names of our own app Dendo (owner 16 Dec: opened by its name)
// Owner, 16 Dec 2026: Dendo and Nxa Ride are their own sections in LoopVib (own apps). Only the files that hold their store links and package names; every other file stays free of the name.
const OWN_APPS = new Set(['plugins/withSisterApps.js', 'src/own/door.ts', 'src/lib/sisterApps.ts', 'test/shopOutside.test.ts']);
const walk = (d: string): string[] => readdirSync(d).flatMap(f => { if (f === 'node_modules' || f.startsWith('.') || f === 'dist' || f === 'android' || f === 'ios') return []; const p = join(d, f);
  return statSync(p).isDirectory() ? walk(p) : /\.(tsx?|mjs|js|json)$/.test(f) ? [p] : []; });
test('no "dendo" in the app outside the owner allow-list', () => {
  const me = new URL(import.meta.url).pathname;
  const bad = walk(root).filter(p => p !== me && !OWN_APPS.has(p.slice(root.length))).flatMap(p => { let s = readFileSync(p, 'utf8'); for (const a of ALLOW) s = s.replace(a, ''); return /dendo/i.test(s) ? [p.slice(root.length)] : []; });
  assert.deepEqual(bad, []);
});
test('what people see says Made in India, not a company name', () => {
  assert.match(readFileSync(join(root, 'src/components/MadeBy.tsx'), 'utf8'), /product: 'Made in India'/);
});
