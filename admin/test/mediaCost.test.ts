// The media cost card's checks (pages/MediaCostCard.tsx): prices in paise within range, guesses whole and in range.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { rateProblem, type Rates } from '../src/mediaCost';

const ok: Rates = { storagePerGBMonth: 200, trafficPerGB: 700, transcodePerMin: 50, turnPerGB: 3000, sfuPerPersonMin: 10, workPerHour: 600, hlsSizes: 4, relaySharePct: 20, voiceKbps: 40, videoKbps: 800 };
test('a good set passes; a bad price or guess is named', () => {
  assert.equal(rateProblem(ok), null);
  assert.match(rateProblem({ ...ok, trafficPerGB: -1 }) ?? '', /Traffic/);
  assert.match(rateProblem({ ...ok, workPerHour: -5 }) ?? '', /work/);
  assert.match(rateProblem({ ...ok, relaySharePct: 101 }) ?? '', /relay/);
  assert.match(rateProblem({ ...ok, hlsSizes: 2.5 }) ?? '', /sizes/);
});
