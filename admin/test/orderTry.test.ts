// The form of the whole-order try-out: rupees become paise, empty fields are left out, a fee that waits wins over a typed one. bodyOf lives in a page, so its text is read here without React.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const src = readFileSync(new URL('../src/pages/OrderTry.tsx', import.meta.url), 'utf8');
test('the page asks the server and works nothing out itself', () => {
  assert.match(src, /\/admin\/shop\/order-try\?ask=true/); assert.match(src, /n\('amount', 100\)/); assert.match(src, /n\('km', 1000\)/); assert.match(src, /!t\('waiting'\)/);
});
