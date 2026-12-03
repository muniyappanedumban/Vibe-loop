// The App designs card (admin/src/pages/AppDesigns.tsx): every design can be seen, switched, started with and changed, for one layer at a time.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const s = readFileSync(new URL('../src/pages/AppDesigns.tsx', import.meta.url), 'utf8');
const py = readFileSync(new URL('../../backend/app/designs_eleven.py', import.meta.url), 'utf8');
const app = readFileSync(new URL('../../mobile/src/theme/eleven.ts', import.meta.url), 'utf8');
test('the App designs card shows every design, light and dark, Glow and Hush', () => {
  assert.match(s, /\/admin\/designs\/looks/); assert.match(s, /checked=\{dark\}/); assert.match(s, /<option value="chat">Hush<\/option>/);
  assert.match(readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8'), /<AppDesigns e=\{e\} \/>/);
});
test('the server, the app and the admin name the same eleven, in the same order', () => {
  const server = [...py.matchAll(/^    "(\w+)": \(\("#/gm)].map(m => m[1]);
  const phone = [...app.match(/ELEVEN_NAMES = \[(.*?)\]/)![1].matchAll(/'(\w+)'/g)].map(m => m[1]);
  const admin = [...s.match(/ELEVEN = \[(.*?)\] as const/)![1].matchAll(/\['(\w+)'/g)].map(m => m[1]);
  assert.equal(server.length, 11); assert.deepEqual(phone, server); assert.deepEqual(admin, server);
});
test('the card only reads; what changes is saved with the layer', () => {
  assert.doesNotMatch(s, /method: '(PUT|POST|PATCH|DELETE)'/); assert.match(s, /e\.upd\(/);
});
