import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const api = __RFS(new URL('../src/lib/api.ts', import.meta.url), 'utf8');
test('every Ads Manager call sends X-Module: ads (adsManagerApp can be refused on the server)', () => {
  assert.match(api, /moduleCall = \(mod: string\)[^\n]*\{ 'x-module': mod \}/);
  assert.match(api, /headers: \{ \.\.\.\(extra \?\? \{\}\), (\.\.\.\(process\.env\.EXPO_PUBLIC_STORE === 'play' \? \{ 'x-app-channel': 'play' \} : \{\}\), )?'content-type'/);       // the app's own headers win
  assert.match(api, /return call<T>\(method, path, body, timeoutMs, stepUp, true, extra\)/);   // kept after a token refresh
  const dir = new URL('../src/ads/', import.meta.url);
  for (const f of readdirSync(dir)) {
    const s = __RFS(new URL(f, dir), 'utf8');
    assert.doesNotMatch(s, /import \{[^}]*\bcall\b[^}]*\} from '..\/lib\/api'/, `${f} imports the plain call`);
  }
});
