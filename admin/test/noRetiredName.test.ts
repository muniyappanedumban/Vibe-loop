// R111 (owner): the name "Dendo" appears nowhere in the admin, in any case. Allowed until the owner moves them: the dendoadd.in staging
// domains and the support@dendo.store address (vibeloop1). A new mention anywhere in the admin sources fails here.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync, statSync, existsSync } from 'node:fs';
import { join } from 'node:path';

const ALLOW = /dendoadd\.in|dendo\.store|A Product of Dendo/gi;      // owner 17 Dec: exactly these words beside the logo, set in admin Websites
function files(dir: string): string[] {
  if (!existsSync(dir)) return [];
  return readdirSync(dir).flatMap(n => { const p = join(dir, n); return statSync(p).isDirectory() ? files(p) : [p]; });
}

test('no "dendo" in the admin (sources, page, public files and any built output)', () => {
  const hits: string[] = [];
  for (const f of [...files('src'), ...files('public'), ...files('dist'), 'index.html'].filter(f => existsSync(f) && /\.(tsx?|html|css|json|svg|js|txt|webmanifest)$/.test(f))) {
    readFileSync(f, 'utf8').split('\n').forEach((line, i) => { if (/dendo/i.test(line.replace(ALLOW, ''))) hits.push(`${f}:${i + 1}`); });
  }
  assert.deepEqual(hits, []);
});

test('no file or folder in the admin is named after it (vibeloop3 LOW)', () => {
  const named = [...files('src'), ...files('public'), ...files('dist')].filter(f => /dendo/i.test(f.replace(ALLOW, '')));
  assert.deepEqual(named, []);
});
