import { test } from 'node:test';
import assert from 'node:assert/strict';
import { bootPaths, withQuery, fill, take, clear, TTL_MS } from '../src/lib/bootBundle';
import { readFileSync } from 'node:fs';

test('each bundled answer is used once, for the same account, within the TTL', () => {
  fill({ '/status': { ok: 1 }, '/pulse': null, '/me/consents': [] }, 'a', 1000);
  assert.deepEqual(take('/status', 'a', 1500), { hit: true, v: { ok: 1 } });
  assert.equal(take('/status', 'a', 1500).hit, false);            // one use
  assert.equal(take('/pulse', 'a', 1500).hit, false);             // null answers are not kept
  assert.equal(take('/me/consents', 'b', 1500).hit, false);       // another account
  fill({ '/x': 1 }, 'a', 0); assert.equal(take('/x', 'a', TTL_MS).hit, false);   // too old
  fill({ '/x': 1 }, 'a', 0); clear(); assert.equal(take('/x', 'a', 1).hit, false);
  fill([1, 2], 'a'); fill('junk', 'a');                          // old or odd servers: nothing kept, nothing thrown
});
test('paths match the exact strings the screens ask for', () => {
  const ps = bootPaths('dev-1', 'android'); assert.ok(ps.length <= 16);
  const src = (f: string) => readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');
  for (const p of ['/me/hush-settings', '/me/consents', '/me/wellbeing', '/status', '/pulse', '/moods/rings', '/motion/assets', '/follow/requests', '/addons/spark', '/me/creator/analytics?days=7'])
    assert.ok(ps.includes(p), p);
  assert.ok(src('components/OurApps.tsx').includes('/apps/family?platform=${PLATFORM}'));
  assert.ok(src('components/AnnouncementHost.tsx').includes('/announcements/pending?trigger=${trigger}&deviceId=${encodeURIComponent(await deviceId())}'));
  assert.ok(src('components/PromoInterstitial.tsx').includes('/promos/slot?surface=launch&platform=${Platform.OS}&deviceId=${encodeURIComponent(await deviceId())}'));
  assert.equal(withQuery(['/a?b=1&c=2']), '/bootstrap?with=%2Fa%3Fb%3D1%26c%3D2');
});
test('api and sync are wired, and only when the switch is on', () => {
  const api = readFileSync(new URL('../src/lib/api.ts', import.meta.url), 'utf8'), sync = readFileSync(new URL('../src/lib/sync.ts', import.meta.url), 'utf8');
  assert.ok(api.includes('BB.wants(path, acct)'));
  assert.match(sync, /features\?\.bootstrapBundle === true/);
  assert.match(sync, /bundledFor = ''; require\('\.\/bootBundle'\)\.clear\(\)/);
});
test('a read asked while /bootstrap is on its way waits for it, then falls back if the bundle lacks it', async () => {
  const { expect: ex, wants, takeAsync } = await import('../src/lib/bootBundle');
  clear(); let done!: () => void; const p = new Promise<void>(r => (done = r));
  ex(['/status', '/pulse'], 'a', p);
  assert.equal(wants('/status', 'a'), true); assert.equal(wants('/status', 'b'), false); assert.equal(wants('/other', 'a'), false);
  const got = takeAsync('/status', 'a'), miss = takeAsync('/pulse', 'a');
  fill({ '/status': { up: 1 } }, 'a'); done();
  assert.deepEqual(await got, { hit: true, v: { up: 1 } }); assert.equal((await miss).hit, false);
  assert.equal(wants('/pulse', 'a'), false);                    // the wait ends with the answer
});
