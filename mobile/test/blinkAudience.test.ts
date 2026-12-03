import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { blinkAudience, blinkChoice, draftHasChoice, BLINK_NOT_YET } from '../src/lib/blinkAudience.ts';
import { sendHelp } from '../src/lib/sendError.ts';
import { nextDelay } from '../src/lib/retryPolicy.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (f: string) => __RFS(new URL('../src/' + f, import.meta.url), 'utf8');

test('a Blink with a choice of people is never sent', () => {
  for (const b of [{ audience: 'custom', include: ['u1'] }, { audience: 'custom' }, { include: ['u1'] }, { audience: 'close', close: true, include: ['u1'] }, { audience: 'everyone', hideFrom: ['u2'] }, { close: true, hideFrom: ['u2'] }, { only: ['u1'] }, { audienceIds: ['u1'] },
    { visibility: 'circle' }, { audience: '' }, { audience: 'Everyone' }, { audience: 5 }, { audience: [] }, { include: 'u1' }, { include: {} }, { include: 0 }, { include: false }, { hideFrom: '' }]) assert.equal(blinkChoice('/sparks', { text: 't', ...b }), BLINK_NOT_YET, JSON.stringify(b));
  for (const b of [null, undefined, 'x', 5, []]) assert.equal(blinkChoice('/sparks', b), BLINK_NOT_YET);
});
test('one without a choice is', () => {
  for (const b of [{}, { close: false }, { close: true }, { audience: 'everyone', close: false }, { audience: 'close', close: true }, { audience: null, include: null, hideFrom: undefined }, { audience: 'everyone', include: [], hideFrom: [] }]) assert.equal(blinkChoice('/sparks', { text: 't', ...b }), null, JSON.stringify(b));
});
test('only Blinks are held: a Mood for chosen people is a real feature', () => {
  for (const p of ['/status', '/posts', '/conv/c1/messages', '/sparks/s1/reply']) assert.equal(blinkChoice(p, { audience: 'selected', audienceIds: ['u1'], hideFrom: ['u2'] }), null, p);
});
test('what the composer says: both fields, agreeing; a quiet one is never public', () => {
  assert.deepEqual(blinkAudience('public'), { audience: 'everyone', close: false });
  for (const a of ['circle', 'quiet', 'custom', undefined, ''] as any[]) assert.deepEqual(blinkAudience(a), { audience: 'close', close: true });
});
test('drafts: one with a choice is held, also after it was saved again', () => {
  for (const b of [{ only: ['u1'] }, { hide: ['u1'] }, { include: ['u1'] }, { hideFrom: ['u1'] }, { pick: { only: ['u1'], hide: [] } }, { pick: { hide: ['u1'] } }, { audience: 'custom' }, { held: true }]) assert.equal(draftHasChoice({ mode: 'story', ...b }), true, JSON.stringify(b));
  for (const b of [{}, { audience: 'public' }, { audience: 'circle' }, { only: [], hide: [] }, { pick: { only: [], hide: [] } }, { held: false }]) assert.equal(draftHasChoice({ mode: 'story', ...b }), false, JSON.stringify(b));
  for (const b of [null, undefined, { mode: 'post', audience: 'quiet' }, { mode: 'thought', only: ['u1'] }]) assert.equal(draftHasChoice(b), false);
});
test('the outbox shows the words as they are and does not try again by itself', () => {
  for (const s of [422, 409]) { assert.equal(sendHelp(s, BLINK_NOT_YET), BLINK_NOT_YET); assert.equal(nextDelay(s, 0), null); }
});
test('the outbox asks before it uploads or sends, keeps the item, goes on with the next', () => {
  const o = src('lib/outbox.ts'), i = o.indexOf('blinkChoice(it.path, it.body)'); assert.ok(i > 0 && i < o.indexOf('uploadResumable(it.file') && i < o.indexOf("call<any>('POST', it.path"));
  assert.match(o, /if \(no\) \{ patch\(it\.id, \{ status: 'failed', error: no, errorStatus: 422 \}\); continue; \}/);
});
test('the composer offers no choice of people, and every Blink body says who sees it', () => {
  const s = src('screens/Studio.tsx'); for (const w of ['Only…', 'Hide from', 'hideFrom', 'include:', "'custom'", 'pick.only']) assert.ok(!s.includes(w), w);
  assert.equal(s.split('...blinkAudience(audience)').length - 1, 3);
  const closes = s.split("close={audience !== 'public'}").length - 1, bare = s.split("close: audience !== 'public'").length - 1; assert.deepEqual([closes, bare], [1, 1]);   // the voice Blink, which sends close alone, and the offline demo's own list, which sends nothing
  assert.match(s, /if \(mode === 'story' && heldChoice\) return show/); assert.match(s, /mode === 'story' && !heldChoice && !tray\.items\.length \? <VoiceBlink/);
});
test('app and server say the same sentence', () => { const py = __RFS(new URL('../../backend/app/routes_media.py', import.meta.url), 'utf8'); assert.ok(py.includes(`BLINK_NOT_YET = "${BLINK_NOT_YET}"`)); });
