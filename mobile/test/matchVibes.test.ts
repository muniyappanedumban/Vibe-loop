import { test } from 'node:test';
import assert from 'node:assert/strict';
import { matchStatus, minutesTo, sideTeam, NO_BETTING } from '../src/lib/matchVibes';

test('status from the window', () => {
  const m = { opensAt: 1000, closesAt: 2000 };
  assert.equal(matchStatus(m, 999), 'soon'); assert.equal(matchStatus(m, 1500), 'open'); assert.equal(matchStatus(m, 2001), 'closed');
  assert.equal(minutesTo(120001, 0), 3); assert.equal(minutesTo(0, 5), 0);
});
test('side badge and no betting line', () => {
  const m = { home: 'Chennai', away: 'Mumbai' };
  assert.equal(sideTeam(m, 'home'), 'Chennai'); assert.equal(sideTeam(m, 'away'), 'Mumbai'); assert.equal(sideTeam(m, null), null);
  assert.ok(NO_BETTING.startsWith('No betting'));
});
