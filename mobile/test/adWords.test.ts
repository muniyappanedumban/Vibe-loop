// Ads, owner's text of 26 Dec (ADS_GAPS_26DEC.md), app side: the rules are the website's (web/src/freeAdsModel.ts), so both say the same.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { altOf, asksFor, buttonsFor, captionEdit, captionsText, firstWay, fitWay, formatName, freeKindProblem, freeProblem, kindOf, linkName, linkPreview, linkShape, mayRenew, NO_WORDS, paidNote, partsOf, placeName, readAllowed, readCaptions, readLinkCheck, readTags, rulesOf, runChoices, SAY_TONE, sayOf, tagProblem, ways, wordsBody, wordsForm, wordsOf, wordsProblem, type Allowed, aboutOf, datesProblem, istText, readIst } from '../src/ads/adWords';

const free = { open: true, ok: true, why: '', leftThisMonth: 2, days: 7, viewsADay: 500, running: 1, renewals: 0, formats: ['image', 'text'], places: ['feed', 'explore'], states: [], review: true };
const A = (over: Partial<Allowed> = {}): Allowed => readAllowed({ free, paid: { ok: true, why: '', draft: true }, gifts: [], links: ['inside', 'website'], tagline: true, ...over })!;

test('G1: an older or cut answer leaves the form as it was; a usable one is made safe to read', () => {
  assert.equal(readAllowed(null), null);
  assert.equal(readAllowed({ detail: 'Not found' }), null);
  assert.equal(readAllowed({ free: {}, paid: null }), null);
  const a = readAllowed({ free: { open: 1, ok: true, places: ['feed', 3] }, paid: { ok: true } })!;
  assert.equal(a.free.open, false);                 // only a real true opens anything
  assert.deepEqual(a.free.places, ['feed']);
  assert.deepEqual(a.gifts, []); assert.deepEqual(a.links, []); assert.equal(a.tagline, false); assert.equal(a.paid.draft, true);
});

test('G1: the ways to pay: gift, free, paid; a new ad starts free only while paid ads cannot be sent', () => {
  assert.deepEqual(ways(A({ free: { ...free, open: false } })), []);
  const gift = { id: 'g1', days: 5, viewsADay: 0, places: ['feed'], until: 0, note: 'Diwali help' };
  const w = ways(A({ gifts: [gift] }));
  assert.deepEqual(w.map(x => x.id), ['gift:g1', 'free', 'paid']);
  assert.equal(w[0].viewsADay, null); assert.equal(w[0].note, 'Diwali help'); assert.equal(w[1].left, 2);
  assert.equal(firstWay(A({ gifts: [gift] })), 'paid');
  assert.equal(firstWay(A({ gifts: [gift], paid: { ok: false, why: 'Paid ads are not open for this account', draft: false } })), 'gift:g1');
  assert.equal(firstWay(A({ paid: { ok: false, why: '', draft: false }, free: { ...free, ok: false, why: 'No free ads are left this month' } })), 'paid');
  assert.equal(firstWay(null), 'paid');
});

test('G1: paid ads closed for now: a draft can still be prepared; only an account without paid ads at all is stopped', () => {
  const why = 'Paid ads aren\'t open yet. You can prepare one; it is kept as a draft.';      // ads_free.allowed: paid.ok false, draft true
  assert.deepEqual(paidNote(A({ paid: { ok: false, why, draft: true } })), { text: why, stop: false });
  assert.deepEqual(paidNote(A({ paid: { ok: false, why: 'Paid ads aren\'t open for your kind of account.', draft: false } })), { text: 'Paid ads aren\'t open for your kind of account.', stop: true });
  assert.equal(paidNote(A()), null); assert.equal(paidNote(null), null);      // open, or an older server: nothing is said
});

test('G1: choosing a free way changes only what the server would refuse', () => {
  const a = A({ gifts: [{ id: 'g1', days: 3, viewsADay: 100, places: ['explore'], until: 0 }] });
  assert.deepEqual(rulesOf(a, ''), { days: 7, viewsADay: 500, places: ['feed', 'explore'], formats: ['image', 'text'], review: true });
  assert.deepEqual(rulesOf(a, 'g1'), { days: 3, viewsADay: 100, places: ['explore'], formats: null, review: true });
  assert.equal(rulesOf(a, 'gone'), null);
  assert.deepEqual(fitWay('free', a, ['feed', 'flicks'], 14), { pricing: 'free', giftId: '', places: ['feed'], days: 7 });
  assert.deepEqual(fitWay('gift:g1', a, ['feed'], 7), { pricing: 'free', giftId: 'g1', places: ['explore'], days: 3 });
  assert.deepEqual(fitWay('paid', a, ['flicks'], 30), { pricing: 'cpm', giftId: '', places: ['flicks'], days: 30 });
  assert.equal(fitWay('gift:gone', a, ['feed'], 7), null);
  assert.equal(freeProblem(rulesOf(a, ''), ['feed'], 7), null);
  assert.match(freeProblem(rulesOf(a, ''), ['feed'], 8)!, /at most 7 days/);
  assert.match(freeProblem(rulesOf(a, 'g1'), ['feed'], 2)!, /places shown/);
  assert.equal(freeKindProblem(rulesOf(a, ''), []), null); assert.equal(freeKindProblem(rulesOf(a, ''), ['click_to_chat', 'image']), null); assert.equal(freeKindProblem(rulesOf(a, 'g1'), ['lead_form']), null); assert.equal(freeKindProblem(null, ['lead_form']), null);
  assert.equal(freeKindProblem(rulesOf(a, ''), ['click_to_chat', 'lead_form']), 'A free ad can be: Image, Text');
  assert.equal(placeName('feed'), 'Glow stream'); assert.equal(placeName('video_pre'), 'Before a video'); assert.equal(placeName('new_place'), 'new_place');
  assert.deepEqual(runChoices(null, 7), [3, 7, 14, 30]);
  assert.deepEqual(runChoices(null, 10), [3, 7, 14, 30, 10]);
  assert.deepEqual(runChoices(5, 3), [3, 5]);
  assert.deepEqual(runChoices(2, 3), [2]);
});

test('G1: free and gift ads have their own label; a free ad runs once more only when it ended with runs left', () => {
  assert.equal(kindOf({ pricing: 'cpm' }), 'paid');
  assert.equal(kindOf({ pricing: 'free', free: { viewsADay: null, days: 7, gift: true, renewalsLeft: 0 } }), 'gift');
  const ended = { pricing: 'free', status: 'completed', endAt: 1000, free: { viewsADay: 500, days: 7, gift: false, renewalsLeft: 1 } };
  assert.equal(mayRenew(ended, 2000), true);
  assert.equal(mayRenew({ ...ended, free: { ...ended.free, renewalsLeft: 0 } }, 2000), false);
  assert.equal(mayRenew({ ...ended, status: 'active' }, 500), false);
  assert.equal(mayRenew({ ...ended, pricing: 'cpm' }, 2000), false);
  assert.equal(formatName('flick'), 'Short video'); assert.equal(formatName('blink'), 'Story'); assert.equal(formatName('video'), 'Video'); assert.equal(formatName('click_to_chat'), 'Click to chat');
});

test('G10: the server\'s word wins; without one the same words come from the status', () => {
  assert.deepEqual(sayOf({ status: 'paused', say: { key: 'money', label: 'On hold: not enough money', by: 'money' } }), { key: 'money', label: 'On hold: not enough money', by: 'money' });
  assert.deepEqual(sayOf({ status: 'pending' }), { key: 'review', label: 'Being checked' });
  assert.deepEqual(sayOf({ status: 'rejected', reviewNote: ' Blurred picture ' }), { key: 'rejected', label: 'Not approved', reason: 'Blurred picture' });
  assert.equal(sayOf({ status: 'changes' }).reason, 'Our team asked for a change');
  assert.deepEqual(sayOf({ status: 'approved', startAt: 2000, endAt: 3000 }, 1000), { key: 'scheduled', label: 'Scheduled', from: 2000 });
  assert.equal(sayOf({ status: 'active', startAt: 1000, endAt: 3000 }, 2000).label, 'Running');
  assert.equal(sayOf({ status: 'active', startAt: 1000, endAt: 3000 }, 4000).label, 'Ended');
  assert.equal(sayOf({ status: 'on_hold' }).label, 'On hold by LoopVib');
  assert.equal(sayOf({ status: 'cancelled' }).label, 'Stopped');
  assert.equal(sayOf({ status: 'waiting_list' }).label, 'Waiting list');
  assert.equal(sayOf({ status: null }).label, '');
});

test('G11: no money questions about a free ad', () => {
  assert.deepEqual(asksFor(true).map(a => a[0]), ['numbers', 'again']);
  assert.deepEqual(asksFor(false).map(a => a[0]), ['numbers', 'money', 'again', 'refund']);
});

test('G3 and G12: only typed words go; hashtags and captions are read like the server reads them', () => {
  assert.deepEqual(readTags('#Diwali sale, #diwali  offers'), ['Diwali', 'sale', 'offers']);
  assert.deepEqual(readTags('#a #b #c #d #e #f'), ['a', 'b', 'c', 'd', 'e']);
  assert.equal(tagProblem(['தீபாவளி', 'दिवाली', 'sale2026']), null);
  assert.match(tagProblem(['ok', '<script>'])!, /one word of letters and numbers/);
  assert.match(tagProblem(['_x'])!, /one word/);
  assert.match(tagProblem(['x'.repeat(31)])!, /at most 30/);
  assert.deepEqual(readCaptions('0:00-0:03 Fresh tea\n\n0:03 - 0:06 Open till 10').rows, [{ at: 0, until: 3, text: 'Fresh tea' }, { at: 3, until: 6, text: 'Open till 10' }]);
  assert.match(readCaptions('0:05-0:02 Back').problem!, /Line 1 .* ends before it starts/);
  assert.match(readCaptions('0:00-0:03 A\n0:02-0:04 B').problem!, /Line 2 .* before the line above/);
  assert.match(readCaptions('0:50-1:10 Too long').problem!, /at most 60 seconds/);
  assert.equal(captionsText([{ at: 0, until: 3.5, text: 'Hi' }]), '0:00-0:03.5 Hi');
  assert.deepEqual(wordsBody(NO_WORDS), {});
  const form = { ...NO_WORDS, tagline: '  Fresh   daily ', hashtags: '#sale', alt: 'A bowl of pongal', langs: [{ code: 'ta', title: 'புதிய', body: '', tagline: '', offer: '' }] };
  const body = wordsBody(form);
  assert.deepEqual(body, { tagline: 'Fresh daily', hashtags: ['sale'], alt: 'A bowl of pongal', langs: { ta: { title: 'புதிய' } } });
  assert.deepEqual(partsOf(body, { tagline: true, access: false }), { tagline: 'Fresh daily', hashtags: ['sale'] });
  assert.deepEqual(partsOf(body, { tagline: false, access: true }), { alt: 'A bowl of pongal', langs: { ta: { title: 'புதிய' } } });
  assert.equal(wordsProblem({ ...NO_WORDS, langs: [form.langs[0], form.langs[0]] }), 'Each language stands in the list once');
  assert.deepEqual(wordsForm(body).hashtags, '#sale');
  assert.equal(wordsOf({ creative: { tagline: 'Hi', hashtags: ['a', 3, ''] } }).tagline, 'Hi');
  assert.deepEqual(wordsOf({ creative: { hashtags: ['a', 3, ''] } }).hashtags, ['a']);
  assert.equal(wordsOf({ offer: '10% off', creative: { offer: 'old' } }).offer, '10% off');
  assert.equal(altOf({ creative: { alt: '  A bowl  ' } }), 'A bowl');
  assert.equal(altOf({ alt: 'x'.repeat(300) })!.length, 200);
  assert.equal(altOf(null), undefined);
});

test('G6: the phone\'s quick look at a link, in the server\'s words; the names of other apps come from the server', () => {
  assert.equal(linkShape(''), null);
  assert.equal(linkShape('https://anbu.in/shop'), null);
  assert.equal(linkShape('http://anbu.in'), 'A link starts with https://');
  assert.match(linkShape('https://loopvib.app@other.site/x')!, /site name/);        // looks like LoopVib, opens elsewhere
  assert.match(linkShape('https://bit.ly/abc')!, /short link hides where it goes/);
  assert.equal(linkShape('https://maps.app.goo.gl/xyz'), null);
  assert.deepEqual(linkPreview('https://loopvib.app/p/12'), { host: 'loopvib.app', path: '/p/12', inside: true });
  assert.deepEqual(linkPreview('https://www.anbu.in'), { host: 'anbu.in', path: '/', inside: false });
  assert.equal(linkPreview('https://anbu.in/' + 'a'.repeat(80))!.path.length, 58);
  assert.equal(linkPreview('anbu.in'), null);
  assert.equal(linkName('inside'), 'A page inside LoopVib');
  assert.equal(linkName('chat', { chat: 'Chat app' }), 'Chat app');
  assert.equal(linkName('unknown'), 'unknown');
  assert.equal(readLinkCheck({ detail: 'x' }), null);
  assert.deepEqual(readLinkCheck({ ok: false, why: 'Closed' }), { ok: false, why: 'Closed' });
});

test('G9: a more button is offered only where it opens something', () => {
  const more = ['Visit website', 'View profile', 'Follow us', 'Join now'];
  assert.deepEqual(buttonsFor(more, null), more);      // the server sends the business's profile with a plain ad too
  assert.deepEqual(buttonsFor(more, 'image'), more);
  assert.deepEqual(buttonsFor(more, 'click_to_chat'), []);
});

test('the conditions of an offer go with the other words, and an ad tells its kind of business and last day', () => {
  const w = { ...NO_WORDS, terms: '  Till 31 December,\n one each ' };
  assert.deepEqual(wordsBody(w), { terms: 'Till 31 December, one each' }); assert.equal(wordsForm({ terms: 'One each' }).terms, 'One each');
  assert.deepEqual(partsOf({ terms: 'One each', alt: 'Tea' }, { tagline: true, access: false }), { terms: 'One each' }); assert.deepEqual(partsOf({ terms: 'One each' }, { tagline: false, access: true }), {});
  assert.equal(wordsOf({ creative: { terms: ' One each ' } }).terms, 'One each'); assert.equal(wordsOf({}).terms, undefined);
  assert.deepEqual(aboutOf({ about: { category: 'food', until: 5 } }), { category: 'food', until: 5 }); assert.deepEqual(aboutOf({ about: { category: 'other', until: 5 } }), { category: '', until: 5 });
  for (const x of [null, {}, { about: null }, { about: { category: 'other' } }, { about: 'x' }]) assert.equal(aboutOf(x), null);
});

test('the dates of one version: India time, a day alone is the whole day, and only inside the days of the ad', () => {
  const at = (iso: string) => Date.parse(iso + '+05:30'), c = { startAt: at('2026-12-20T10:00'), endAt: at('2027-01-05T10:00') }, now = at('2026-12-21T09:00');
  assert.equal(readIst('25-12-2026'), at('2026-12-25T00:00')); assert.equal(readIst('27-12-2026', true), at('2026-12-27T23:59')); assert.equal(readIst(' 25-12-2026  18:30 '), at('2026-12-25T18:30')); assert.equal(readIst('  '), null);
  for (const x of ['31-02-2027', 'Friday', '25-12-2026 25:00']) assert.ok(Number.isNaN(readIst(x)), x);
  assert.equal(istText(at('2026-12-25T18:30')), '25-12-2026 18:30'); assert.equal(istText(null), ''); assert.equal(readIst(istText(at('2026-12-25T18:30'))), at('2026-12-25T18:30'));
  const no = (a: string, b: string) => datesProblem({ from: readIst(a), until: readIst(b, true) }, c, now);
  assert.equal(no('25-12-2026', '27-12-2026'), null); assert.equal(no('', '27-12-2026'), null); assert.equal(no('25-12-2026', ''), null);
  assert.match(no('27-12-2026', '25-12-2026')!, /after the first/); assert.match(no('', '20-12-2026')!, /not in the past/); assert.match(no('06-01-2027', '')!, /outside/); assert.match(no('Friday', '')!, /25-12-2026/);
});

test('G12: the lines under a video ad go to the shared player; broken ones are left out', () => {
  assert.equal(captionEdit(null), undefined); assert.equal(captionEdit({ captions: [] }), undefined); assert.equal(captionEdit({ captions: [{ at: 3, until: 2, text: 'Back' }, { at: 0, until: 1, text: '  ' }, null] }), undefined);
  assert.deepEqual(captionEdit({ captions: [{ at: 0, until: 3, text: ' Fresh tea ' }] }), { trimStart: 0, trimEnd: 0, speed: 1, captions: [{ text: 'Fresh tea', at: 0, until: 3, align: 'center', style: 'clean' }] });
  assert.equal(captionEdit({ creative: { captions: [{ at: 0, until: 3, text: 'Hi' }] } }, 240)!.captions[0].up, 240);
  const src = fs.readFileSync(path.join(import.meta.dirname, '..', 'src', 'components', 'Sponsored.tsx'), 'utf8');
  for (const m of src.matchAll(/<VideoClip [^>]*uri=\{(clip|abs\(clip\.url\)!)\}[^>]*>/g)) assert.match(m[0], /edit=\{captionEdit\(ad/, m[0]);
  assert.equal([...src.matchAll(/edit=\{captionEdit\(ad/g)].length, 3);      // the feed, the full page and the ad before a video
  assert.doesNotMatch(src, /\?\? ad\.mediaUrl/);      // a video of the plain form is never drawn as a picture again
});

test('words people read: in the shared list, never "unlimited" or "lifetime", no other company\'s names in the app', () => {
  const dir = path.join(import.meta.dirname, '..', 'src', 'ads');
  const words = fs.readFileSync(path.join(dir, 'adWords.ts'), 'utf8'), extras = fs.readFileSync(path.join(dir, 'adExtras.tsx'), 'utf8');
  const dated = fs.readFileSync(path.join(dir, 'adVersions.tsx'), 'utf8'); assert.doesNotMatch(dated, /\$t\(K \+ '[a-z_]+' \+/);
  assert.doesNotMatch(words + extras + dated, /unlimited|lifetime/i);
  assert.doesNotMatch(words + extras + dated, /instagram|whatsapp|youtube|facebook|telegram|twitter/i);
  // every word stands as a plain $t(K + 'name', 'English'), so the translators' list (scripts/collect-keys.mjs) finds it, and a status or a question has the same word as in adWords.ts
  const used = new Map([...extras.matchAll(/\$t\(K \+ '([a-z_0-9]+)', '((?:[^'\\]|\\.)*)'/g)].map(m => [m[1], m[2]])); assert.ok(used.size > 60);
  assert.doesNotMatch(extras, /\$t\(K \+ '[a-z_]+' \+/);
  for (const k of Object.keys(SAY_TONE)) assert.ok(used.has('st_' + k), 'st_' + k);
  for (const s of ['draft', 'pending', 'changes', 'rejected', 'paused', 'approved', 'active', 'completed', 'cancelled', 'archived', 'on_hold', 'money']) { const w = sayOf({ status: s }); assert.equal(used.get('st_' + w.key), w.label, s); }
  const day = 86400e3, now = Date.now(); assert.equal(used.get('st_scheduled'), sayOf({ status: 'approved', startAt: now + day, endAt: now + 2 * day }, now).label);
  for (const [k, en] of asksFor(false)) assert.equal(used.get('ask_' + k), en);
});

test('ideas for a line stand beside every headline and the tagline, and there are never two lists of ready lines', () => {
  const b = fs.readFileSync(path.join(import.meta.dirname, '../src/screens/Business.tsx'), 'utf8'), x = fs.readFileSync(path.join(import.meta.dirname, '../src/ads/adExtras.tsx'), 'utf8');
  assert.equal(b.match(/<RajiAdIdeas kind="headline" [^>]*?=> setTitle\(l\.slice\(0, 80\)\)/g)?.length, 2);
  assert.match(x, /taglines && !ideas \? <ReadyTaglines/); assert.match(x, /<RajiAdIdeas about=\{about\}/);
});
