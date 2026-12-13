import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
test('R193: a 403 id_pending opens IdCheck; the screen sends to the vault upload and back to Main when open', () => {
  const api = readFileSync('src/lib/api.ts', 'utf8'), app = readFileSync('App.tsx', 'utf8'), s = readFileSync('src/screens/IdCheck.tsx', 'utf8');
  assert.match(api, /data\?\.code === 'id_pending'\) useGate\.setState\(\{ kind: 'id_pending'/);
  assert.match(app, /net\.kind === 'id_pending'[\s\S]*?routes: \[\{ name: 'IdCheck' \}\]/);
  assert.match(s, /navigate\('MyTrustDoc', \{ kinds: s\.kinds \}\)/);
  assert.match(s, /routes: \[\{ name: 'Main' \}\]/);
  assert.doesNotMatch(s, /'#[0-9A-Fa-f]{3,8}'/);
});
