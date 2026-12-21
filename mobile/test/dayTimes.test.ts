import { test } from 'node:test';
import assert from 'node:assert/strict';
import { dayTimes } from '../src/lib/dayTimes';

test('Chennai, 21 Dec 2026: order and rough clock times', () => {
  const t = dayTimes(new Date(2026, 11, 21), 13.0827, 80.2707);
  const order = [t.fajr, t.sunrise, t.dhuhr, t.asr, t.sunset, t.isha].map(x => x!.getTime());
  assert.deepEqual([...order].sort((a, b) => a - b), order);
  const ist = (d?: Date) => { const m = (d!.getUTCHours() * 60 + d!.getUTCMinutes() + 330) % 1440; return m / 60; };
  assert.ok(ist(t.sunrise) > 6.2 && ist(t.sunrise) < 6.6, 'sunrise about 6:25');
  assert.ok(ist(t.sunset) > 17.6 && ist(t.sunset) < 17.9, 'sunset about 5:45');
  assert.ok(t.rahu![0] > t.sunrise! && t.rahu![1] < t.sunset!);
});
