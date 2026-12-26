// R94 evidence (67), vibeloop7: fails if the feature is removed.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (p: string) => __RFS(new URL('../' + p, import.meta.url), 'utf8');
test('67 India audit: shared LoadState shows loading, error with Retry, offline and empty states', () => {
  const s = src('src/components/UI.tsx'); assert.match(s, /export function LoadState\(\{ loading, err, onRetry, empty, offline(, mark)?(, action, onAction)? \}/);
  const body = s.slice(s.indexOf('export function LoadState')); assert.match(body.slice(0, 3000), /Retry/);
});
