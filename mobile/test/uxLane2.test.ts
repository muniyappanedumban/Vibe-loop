// UX gaps 9, 10, 16, 17 (vibeloop8, lane 2): the pure parts behind the acting-as chip, the planned-work note,
// form resume and the last look before posting.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { actingAs } from '../src/lib/actingAs.ts';
import { publishWarnings, linkLooksRight, blocks } from '../src/lib/publishCheck.ts';
import { nextPlanned, soonKey, SOON_AHEAD_MS } from '../src/lib/plannedWork.ts';
import { queuedDraft, canOpenQueued } from '../src/lib/queuedDraft.ts';
import { FORM_KEY, FORM_KEEP_MS, FORMS, formWorth } from '../src/lib/draftLocal.ts';

const A = { id: 'a', handle: 'asha', name: 'Asha', hue: 10 };
const B = { id: 'b', handle: 'bala', name: 'Bala', hue: 20 };

test('acting-as: only when there is a choice to get wrong', () => {
  assert.equal(actingAs([A], 'a'), null);                                   // one account, no creator profile
  assert.equal(actingAs([A, B], null), null);                               // nobody signed in
  assert.deepEqual(actingAs([A, B], 'b', null, 'u.jpg'), { name: 'Bala', handle: 'bala', hue: 20, avatar: 'u.jpg', kind: 'account' });
  const c = actingAs([A], 'a', { name: '  Asha Studio ', avatar: 'c.jpg' });
  assert.equal(c?.kind, 'creator'); assert.equal(c?.name, 'Asha Studio'); assert.equal(c?.avatar, 'c.jpg');
  assert.equal(actingAs([A], 'a', { name: '   ' }), null);                  // an empty creator name is not a creator profile
});

test('last look: warnings and which ones stop the button', () => {
  const now = 1_000_000;
  assert.deepEqual(publishWarnings({ mode: 'post', text: ' ', media: 0, now }), ['empty']);
  assert.deepEqual(publishWarnings({ mode: 'post', text: 'hi', media: 0, now }), ['no_media']);
  assert.deepEqual(publishWarnings({ mode: 'thought', text: 'hi', media: 0, now }), []);
  assert.deepEqual(publishWarnings({ mode: 'post', text: '', media: 1, link: 'htp:/x', linkOn: true, now }), ['bad_link']);
  assert.deepEqual(publishWarnings({ mode: 'post', text: '', media: 1, link: 'htp:/x', linkOn: false, now }), []);   // link part off
  assert.deepEqual(publishWarnings({ mode: 'post', text: 'a', media: 1, schedAt: now + 30_000, now }), ['too_soon']);
  assert.deepEqual(publishWarnings({ mode: 'story', text: 'a', media: 1, schedAt: now + 30_000, now }), []);
  assert.ok(linkLooksRight('https://shop.example.in/a?b=1')); assert.ok(!linkLooksRight('http://example.in')); assert.ok(!linkLooksRight('https://nodot'));
  assert.ok(blocks(['empty'])); assert.ok(blocks(['too_soon'])); assert.ok(blocks(['bad_link'])); assert.ok(!blocks(['no_media'])); assert.ok(!blocks([]));
});

test('planned work: the next one within two days, unless closed', () => {
  const now = 5_000_000;
  const n1 = { title: 'Upgrade', startsAt: now + 3_600_000, until: now + 7_200_000 };
  const n2 = { title: 'Later', startsAt: now + 10 * 3_600_000 };
  const far = { title: 'Far', startsAt: now + SOON_AHEAD_MS + 1 };
  const begun = { title: 'Now', startsAt: now - 1 };
  assert.equal(nextPlanned(null, now, null), null);
  assert.equal(nextPlanned([far, begun, { title: 'No start' }], now, null), null);
  assert.deepEqual(nextPlanned([n2, n1, far], now, null), n1);
  assert.deepEqual(nextPlanned([n2, n1], now, soonKey(n1)), n2);         // closed one is skipped, the next still shows
});

test('form resume: one copy per account and form, a month at most', () => {
  assert.equal(FORM_KEY('storeOpen', 'u/1'), 'vl.form.u_1.storeOpen');
  assert.equal(FORM_KEY('businessSetup', null), 'vl.form.anon.businessSetup');
  assert.notEqual(FORM_KEY('storeOpen', 'a'), FORM_KEY('storeOpen', 'b'));
  assert.deepEqual([...FORMS], ['storeOpen', 'businessSetup']);
  const now = 9e12;
  assert.ok(formWorth({ value: { s: {} }, at: now - 1000 }, now));
  assert.ok(!formWorth({ value: { s: {} }, at: now - FORM_KEEP_MS - 1 }, now));
  assert.ok(!formWorth({ value: null as any, at: now }, now));
  assert.ok(!formWorth(null, now));
});

test('every new screen part stays behind its own switch', () => {
  const read = (f: string) => readFileSync(new URL(`../${f}`, import.meta.url), 'utf8');
  assert.match(read('App.tsx'), /needs\('pastAnnouncements', PastAnnouncements\)/);
  assert.match(read('App.tsx'), /needs\('feedbackAnytime', SendFeedback\)/);
  assert.match(read('src/components/ActingAsChip.tsx'), /actingAsChip/);
  assert.match(read('src/screens/Studio.tsx'), /useSwitch\('publishFinalCheck'\)/);
  assert.match(read('src/components/UI.tsx'), /features\?\.avatarFallback === true/);
  assert.match(read('src/lib/drafts.ts'), /formResume/);
});

test('open draft: a post that did not go out opens as it was, and never for more people', () => {
  const long = 'x'.repeat(900);
  const t = queuedDraft({ kind: 'post', body: { kind: 'thought', text: long, audience: 'circle', bg: 'sun', hue: 12, publishAt: 5_000, link: 'https://a.in', poll: { q: 'Tea?', options: ['Yes', 'No'], right: 1, why: 'Because' } } });
  assert.equal(t.body.mode, 'thought'); assert.equal(t.body.text, long); assert.equal(t.body.audience, 'circle'); assert.equal(t.body.schedAt, 5_000); assert.equal(t.link, 'https://a.in');
  assert.deepEqual([t.body.pollQ, t.body.pollO, t.body.quizRight, t.body.quizWhy], ['Tea?', 'Yes, No', 'No', 'Because']); assert.deepEqual(t.media, []);
  const p = queuedDraft({ kind: 'post', body: { kind: 'photo', text: '', audience: 'chosen', chosen: { mode: 'except', ids: ['u1'] } }, file: { uri: 'file:///a.jpg', mime: 'image/jpeg' } });
  assert.deepEqual([p.body.audience, p.body.chosen], ['chosen', { mode: 'except', people: [] }]); assert.deepEqual(p.media, [{ uri: 'file:///a.jpg', kind: 'image', mime: 'image/jpeg' }]);
  const story = (b: object) => queuedDraft({ kind: 'spark', body: { text: 's', hours: 6, ...b } }).body;
  assert.deepEqual([story({ audience: 'close', close: true }).audience, story({ audience: 'everyone', close: false }).audience, story({ audience: 'custom', include: ['u1'] }).audience, story({ audience: 'everyone', hideFrom: ['u1'] }).audience, story({ audience: 'new-kind' }).audience],
    ['circle', 'public', 'chosen', 'chosen', 'circle']);
  assert.equal(story({}).hours, 6); assert.equal(queuedDraft({ kind: 'post', body: null }).body.text, '');
  assert.equal(canOpenQueued({ kind: 'post', body: { text: 'a' } }), true); assert.equal(canOpenQueued({ kind: 'post', body: { mediaUrl: '/m/1.jpg' } }), false); assert.equal(canOpenQueued({ kind: 'msg', body: {} }), false);
});
test('open draft: the queued copy goes only when the new one has gone out', () => {
  const box = readFileSync(new URL('../src/screens/OutboxScreen.tsx', import.meta.url), 'utf8'), make = readFileSync(new URL('../src/screens/Studio.tsx', import.meta.url), 'utf8');
  assert.ok(box.includes("nav.navigate('NewPost', { queued: i.id })")); assert.ok(!/open_draft[^\n]{0,200}discard\(/.test(box));
  assert.ok(make.includes('const sent = () => { draft.discard(); replaced(); }')); assert.ok((make.match(/\bsent\(\)/g) ?? []).length >= 6);
});
