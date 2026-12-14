import { test } from 'node:test';
import assert from 'node:assert/strict';
import { isDue, backupName, toPrune, mediaOf, DAY_MS } from '../src/chat/autoBackup.ts';

test('daily backup is due only when on and a day has passed', () => {
  const now = 10 * DAY_MS;
  assert.equal(isDue({ on: false, wifiOnly: true, media: false, lastAt: 0 }, now), false);
  assert.equal(isDue({ on: true, wifiOnly: true, media: false, lastAt: 0 }, now), true);
  assert.equal(isDue({ on: true, wifiOnly: true, media: false, lastAt: now - DAY_MS + 1 }, now), false);
});

test('only the newest 7 automatic backups are kept, other files are never touched', () => {
  const names = Array.from({ length: 9 }, (_, i) => backupName(Date.UTC(2026, 11, 1 + i))).concat(['mine.vlbackup', 'media']);
  assert.deepEqual(toPrune(names), ['auto-2026-12-02.vlbackup', 'auto-2026-12-01.vlbackup']);
});

test('media copies take plain links only, never sealed or deleted ones', () => {
  const msgs: any = { c1: [
    { id: 'a', attachment: { url: 'https://x/p.jpg', name: 'p.jpg' } },
    { id: 'b', attachment: { url: 'https://x/s', name: 's', sealed: true } },
    { id: 'c', deleted: true, attachment: { url: 'https://x/d.jpg' } },
    { id: 'd', text: 'hi' }] };
  assert.deepEqual(mediaOf(msgs, [{ id: 'c1' } as any]).map(m => m.id), ['a']);
});
