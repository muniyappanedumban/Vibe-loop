import test from 'node:test';
import assert from 'node:assert/strict';
import { TABS, connectionsOn } from '../src/lib/connections';

test('connections: strict switch, the tabs the owner approved, each once', () => {
  assert.equal(connectionsOn({ connectionsCenter: 'true' }), false); assert.equal(connectionsOn({ connectionsCenter: true }), true);
  const keys = TABS.map(t => t.key); assert.equal(new Set(keys).size, keys.length);
  for (const k of ['requests', 'sent', 'followers', 'following', 'contacts', 'nearby', 'invite', 'blocked']) assert.ok(keys.includes(k as any), k);
});
