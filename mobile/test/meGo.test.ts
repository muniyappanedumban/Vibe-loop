import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { withGo } from '../src/lib/meGo';
test("Me: the owner's order is added after Ads Manager even when an admin list is saved", () => {
  const go = { key: 'go', order: 0 }; const admin = [{ key: 'ads', order: 2 }, { key: 'help', order: 9 }];
  const out = withGo(go, admin); assert.deepEqual(out.map(x => x.key), ['ads', 'go', 'help']); assert.equal(out[1].order, 2);
  const hidden = [...admin, { key: 'go', order: 1 }]; assert.equal(withGo(go, hidden), hidden);
  const src = readFileSync(new URL('../src/screens/MeSections.tsx', import.meta.url), 'utf8'); const row = src.slice(src.indexOf("key: 'go'"), src.indexOf("key: 'content'"));
  assert.deepEqual([...row.matchAll(/label: '([^']+)', sub/g)].map(m => m[1]), ['Store', 'Shopping', 'Travel', 'Drive with LoopVib', 'Lift', 'Worth it', 'Jobs', 'Home services', 'Food, Catering & Events', 'Travel guide', 'All my bookings', 'Orders', 'Ask my town', 'Right now nearby', 'Carts near me', 'Is it only my house?', 'Street problems', 'Town wall']);
  assert.ok(src.indexOf("key: 'go'") > src.indexOf("key: 'ads'") && src.indexOf("key: 'go'") < src.indexOf("key: 'help'"));
});
