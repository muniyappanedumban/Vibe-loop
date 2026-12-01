// A release build can't point at a LAN/emulator API (old APK pointed at 192.168.0.108).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('staging/production builds need an https API', () => {
  const s = __RFS(new URL('../app.config.js', import.meta.url), 'utf8'); assert.match(s, /APP_VARIANT === 'staging' \|\| process\.env\.APP_VARIANT === 'production'\) && !HTTPS_ONLY\)/);
  const eas = JSON.parse(__RFS(new URL('../eas.json', import.meta.url), 'utf8')); for (const p of ['staging', 'production']) assert.match(eas.build[p].env.EXPO_PUBLIC_API_URL, /^https:\/\//);
});
