import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { bannerOf, sendsInBack } from '../src/lib/backPost';
const src = (p: string) => readFileSync(new URL('../' + p, import.meta.url), 'utf8');
const ok = { on: true, online: true, file: true, lossy: false, toChat: false, first: false, voice: false };
test('the page closes at once only when the outbox can send the whole post', () => {
  assert.equal(sendsInBack(ok), true);
  for (const no of [{ on: false }, { online: false }, { file: false }, { lossy: true }, { toChat: true }, { first: true }, { voice: true }]) assert.equal(sendsInBack({ ...ok, ...no }), false, JSON.stringify(no));
});
test('the line at the top of Home never calls a failed or paused thing "sending"', () => {
  const it = (status: any, x: any = {}) => ({ kind: 'post' as const, status, ...x });
  assert.equal(bannerOf([], true), null);
  assert.deepEqual(bannerOf([it('sending', { file: {}, progress: 0.456 })], true), { is: 'sending', n: 1, kind: 'post', pct: 46 });
  assert.deepEqual(bannerOf([it('queued'), it('failed'), { ...it('queued'), kind: 'msg' }], true), { is: 'sending', n: 2, kind: null, pct: null });
  assert.deepEqual(bannerOf([it('failed'), it('paused')], true), { is: 'failed', n: 1, kind: 'post', pct: null });
  assert.deepEqual(bannerOf([it('paused', { file: {}, progress: 0.4 })], true), { is: 'paused', n: 1, kind: 'post', pct: null });
  assert.deepEqual(bannerOf([it('failed')], false), { is: 'offline', n: 1, kind: 'post', pct: null }); assert.deepEqual(bannerOf([], false), { is: 'offline', n: 0, kind: null, pct: null });
});
test('Create hands over the whole post: a trial stays a trial, nothing with removed parts goes out without them, and a second tap is no second post', () => {
  const s = src('src/screens/Studio.tsx'); const box = s.slice(s.indexOf('const toOutbox = () =>'), s.indexOf('const fileOf = () =>'));
  for (const w of ["audience: 'trial'", 'webLink.trim()', 'videoType', 'hook: { id: hook.id', 'aiMade: true', 'chosenBody(audience, chosen)', 'membersBody(audience, minTier, myTiers)', 'sent();']) assert.ok(box.includes(w), w);
  assert.match(s, /const sent = \(\) => \{ draft\.discard\(\); replaced\(\); \};/);
  assert.match(s, /const lossy = \(\) => [^\n]*cuts\.length > 0/); assert.match(s, /if \(tray\.isLocked\(\)\) return;/); assert.match(s, /const release = tray\.hold\(\);[\s\S]*?if \(sendsInBack\([\s\S]{0,220}?try \{\s+if \(!\(await okToUploadNow\([\s\S]{0,140}?\)\) return release\(\);/);
  assert.match(s, /postBackground === true/); assert.match(src('App.tsx'), /startSentPosts\(navRef as any\)/);
  const p = src('src/lib/postSent.ts'); assert.match(p, /onSent\(\(it, r\)/); assert.match(p, /'PostDetail', \{ id: r\.id \}/);
});
