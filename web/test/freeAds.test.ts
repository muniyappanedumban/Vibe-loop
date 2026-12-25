import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { easyBody, type Options } from '../src/shopModel.ts';
import { ASK, NO_WORDS, byKind, captionsText, chooseWay, firstWay, kindOf, mayRenew, readCaptions, readTags, rulesOf, wayOf, ways, wordsBody, wordsForm, wordsProblem, type Allowed } from '../src/freeAdsModel.ts';
const DAY = 86_400_000;
const free = { open: true, ok: true, why: '', leftThisMonth: 1, days: 7, viewsADay: 500, running: 1, renewals: 1, formats: ['image', 'text'], places: ['feed', 'explore'], states: [], review: true };
const a: Allowed = { accountName: 'Business', free, paid: { ok: false, why: 'Paid ads aren’t open yet.', draft: true }, gifts: [], links: ['website'], tagline: true };
const d = { pricing: 'cpm', giftId: '', budget: '500', dailyCap: '100', placements: ['flicks', 'explore'], name: 'Tea' };

test('the choice is asked only when there is more than a paid ad', () => {
  assert.deepEqual(ways(null), []); assert.deepEqual(ways({ ...a, free: { ...free, open: false } }), []);
  const w = ways(a); assert.deepEqual(w.map(x => x.id), ['free', 'paid']); assert.equal(w[0].line, '7 days, shown at most 500 times a day. 1 left this month'); assert.equal(w[1].why, 'Paid ads aren’t open yet.');
  assert.deepEqual(ways({ ...a, paid: { ok: false, why: '', draft: false } }).map(x => x.id), ['free']);
  const g = ways({ ...a, free: { ...free, ok: false, why: 'You used your free ads for this month.', viewsADay: null, leftThisMonth: null }, gifts: [{ id: 'g1', days: 1, viewsADay: 0, places: ['feed'], until: 1, note: 'Diwali' }] });
  assert.equal(g[0].line, '1 day, no limit on how often it is shown. Diwali'); assert.equal(g[1].ok, false); assert.equal(g[1].why, 'You used your free ads for this month.'); assert.equal(g[1].line, '7 days, no limit on how often it is shown');
});

test('a free ad has no budget, stays in its places and ends in time; going back to paid needs a budget again', () => {
  const r = chooseWay(d, 'free', a, 1000, 1000 + 20 * DAY); assert.equal(r.d.pricing, 'free'); assert.equal(r.d.dailyCap, ''); assert.deepEqual(r.d.placements, ['explore']); assert.equal(r.end, 1000 + 7 * DAY); assert.equal(r.d.name, 'Tea'); assert.equal(wayOf(r.d), 'free');
  assert.equal(chooseWay(d, 'free', a, 1000, 1000 + 2 * DAY).end, 1000 + 2 * DAY);
  assert.deepEqual(chooseWay({ ...d, placements: ['search'] }, 'free', a, 0, DAY).d.placements, ['feed']);
  const back = chooseWay({ ...r.d, budget: '0' }, 'paid', a, 0, DAY); assert.deepEqual([back.d.pricing, back.d.budget, back.d.giftId], ['cpm', '500', '']);
  const g = { ...a, gifts: [{ id: 'g1', days: 30, viewsADay: 0, places: ['search'], until: 1 }] }, x = chooseWay(d, 'gift:g1', g, 0, 60 * DAY); assert.deepEqual([x.d.giftId, x.d.placements, x.end, wayOf(x.d)], ['g1', ['search'], 30 * DAY, 'gift:g1']);
  assert.equal(rulesOf(g, 'g1')?.formats, null); assert.deepEqual(rulesOf(g, '')?.formats, ['image', 'text']); assert.equal(rulesOf(g, 'gone'), null); assert.equal(chooseWay(d, 'gift:gone', g, 0, DAY).d, d);
});

test('a new ad starts with what can be sent now', () => {
  assert.equal(firstWay(null), 'paid'); assert.equal(firstWay(a), 'free'); assert.equal(firstWay({ ...a, paid: { ok: true, why: '', draft: true } }), 'paid'); assert.equal(firstWay({ ...a, free: { ...free, ok: false } }), 'paid');
  assert.equal(firstWay({ ...a, gifts: [{ id: 'g1', days: 1, viewsADay: 0, places: ['feed'], until: 1 }] }), 'gift:g1');
});

test('the easy ad: free has no budget and its own number of days', () => {
  const o = { minBudget: 50000, maxPins: 5 } as Options, e = { line: 'Fresh chai all day', photo: null, how: 'pins' as const, circle: null, pins: '600001', budget: '', days: '7' };
  assert.deepEqual(easyBody(e, o, false, { days: 7, giftId: '' }), { body: { line: 'Fresh chai all day', place: { pins: ['600001'] }, free: true, days: 7 } });
  assert.deepEqual(easyBody({ ...e, days: '1' }, o, false, { days: 1, giftId: 'g1' }), { body: { line: 'Fresh chai all day', place: { pins: ['600001'] }, free: true, giftId: 'g1', days: 1 } });
  assert.deepEqual(easyBody({ ...e, days: '8' }, o, false, { days: 7, giftId: '' }), { problem: 'Choose 1 to 7 days' }); assert.deepEqual(easyBody({ ...e, days: '2' }, o, false, { days: 1, giftId: '' }), { problem: 'This ad runs for 1 day' });
  assert.ok('problem' in easyBody(e, o));
});

test('only what was typed is sent, and it comes back the same', () => {
  assert.deepEqual(wordsBody(NO_WORDS), {}); assert.equal(wordsProblem(NO_WORDS), null);
  const w = { ...NO_WORDS, tagline: '  Fresh   tea ', terms: ' One  each ', offer: '20% off', hashtags: '#tea, tea chai #fresh', alt: 'A cup of tea', captions: '0:00-0:03 Fresh tea\n\n0:03 - 0:07.5 All day', langs: [{ code: 'ta', title: 'Tea', body: '', tagline: ' ', offer: '' }, { code: 'hi', title: '', body: '', tagline: '', offer: '' }] };
  const b = wordsBody(w); assert.deepEqual(b, { tagline: 'Fresh tea', terms: 'One each', offer: '20% off', hashtags: ['tea', 'chai', 'fresh'], alt: 'A cup of tea', captions: [{ at: 0, until: 3, text: 'Fresh tea' }, { at: 3, until: 7.5, text: 'All day' }], langs: { ta: { title: 'Tea' } } });
  assert.deepEqual(wordsBody(wordsForm(b)), b); assert.equal(captionsText(b.captions), '0:00-0:03 Fresh tea\n0:03-0:07.5 All day'); assert.equal(readTags('a b c d e f').length, 5);
});

test('a wrong caption line is named', () => {
  assert.match(readCaptions('hello').problem!, /^Line 1 of the captions/); assert.match(readCaptions('0:00-0:03 a\n0:02-0:05 b').problem!, /^Line 2 .* line above/); assert.match(readCaptions('0:05-0:03 a').problem!, /ends before it starts/); assert.match(readCaptions('0:50-1:10 a').problem!, /at most 60 seconds/);
  assert.equal(wordsProblem({ ...NO_WORDS, langs: [{ code: 'ta', title: '', body: '', tagline: '', offer: '' }, { code: 'ta', title: '', body: '', tagline: '', offer: '' }] }), 'Each language stands in the list once');
});

test('kinds of ads, once more, and the questions about one ad', () => {
  const f = { viewsADay: 500, days: 7, gift: false, renewalsLeft: 1 }, cs = [{ pricing: 'cpm' }, { pricing: 'free', free: f }, { pricing: 'free', free: { ...f, gift: true } }];
  assert.deepEqual(cs.map(kindOf), ['paid', 'free', 'gift']); assert.equal(byKind(cs, 'all').length, 3); assert.equal(byKind(cs, 'gift').length, 1);
  assert.equal(mayRenew({ pricing: 'free', status: 'completed', endAt: 5, free: f }, 10), true); assert.equal(mayRenew({ pricing: 'free', status: 'completed', endAt: 5, free: { ...f, renewalsLeft: 0 } }, 10), false); assert.equal(mayRenew({ pricing: 'free', status: 'active', endAt: 50, free: f }, 10), false); assert.equal(mayRenew({ pricing: 'cpm', status: 'completed', endAt: 5 }, 10), false);
  assert.deepEqual(ASK.filter(x => x[2]).map(x => x[0]), ['numbers', 'again']);      // nothing was paid: no money questions
});

test('no other company is named here: the kinds of a link come from the server', () => {
  for (const f of ['freeAds.tsx', 'freeAdsModel.ts']) assert.doesNotMatch(readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8'), /whatsapp|instagram|facebook|youtube/i);
  assert.doesNotMatch(readFileSync(new URL('../src/freeAds.tsx', import.meta.url), 'utf8'), /—/);
});
