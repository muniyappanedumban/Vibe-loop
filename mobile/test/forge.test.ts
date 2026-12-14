import test from 'node:test';
import assert from 'node:assert/strict';
import { cleanHandle, forgeActions, forgeOn } from '../src/lib/forge';

test('forge: strict switch, handle clean-up, and who may do what', () => {
  assert.equal(forgeOn({ vibeForge: 'true' }), false); assert.equal(forgeOn({ vibeForge: true }), true);
  assert.equal(cleanHandle('  @@Riya.Makes '), 'riya.makes');
  const eds = [{ userId: 'u1', handle: 'a', name: 'A', status: 'invited' as const }, { userId: 'u2', handle: 'b', name: 'B', status: 'declined' as const }];
  const author = forgeActions('me', 'me', eds); assert.ok(author.canInvite && author.canRemove(eds[0]) && !author.canRemove(eds[1]));
  const u1 = forgeActions('u1', 'me', eds); assert.ok(u1.canAccept && !u1.canInvite);
  const u2 = forgeActions('u2', 'me', eds); assert.ok(!u2.canAccept && !u2.canLeave);
});
