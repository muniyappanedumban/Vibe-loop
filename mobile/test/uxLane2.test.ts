// UX gaps 9, 10, 16, 17 (vibeloop8, lane 2): the pure parts behind the acting-as chip, the planned-work note,
// form resume and the last look before posting.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { actingAs } from '../src/lib/actingAs.ts';
import { publishWarnings, linkLooksRight, blocks } from '../src/lib/publishCheck.ts';
import { nextPlanned, soonKey, SOON_AHEAD_MS } from '../src/lib/plannedWork.ts';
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
