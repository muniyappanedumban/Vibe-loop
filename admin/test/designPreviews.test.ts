// R110 (vibeloop1): the admin sees each design on a sample screen before switching it on. Read-only: GET only, nothing saved.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const s = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8');
test('the App designs card shows a preview of every design, light and dark, Glow and Hush', () => {
  assert.match(s, /<DesignPreviews names=\{NAMES\} \/>/);
  assert.match(s, /useApi<.*>\('\/admin\/designs\/looks'\)/);
  assert.match(s, /checked=\{dark\}/); assert.match(s, /<option value="chat">Hush<\/option>/);
});
test('the preview is read-only: it never calls e.upd or api() to save', () => {
  const body = s.slice(s.indexOf('function DesignPreviews'), s.indexOf('function ThemeModule'));
  assert.ok(body.length > 200); assert.doesNotMatch(body, /e\.upd|api\(|method: '(PUT|POST|PATCH|DELETE)'/);
});
