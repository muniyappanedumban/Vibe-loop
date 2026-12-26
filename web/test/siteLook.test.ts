import { test } from 'node:test';
import assert from 'node:assert/strict';
import { brandLine, here, MAKER, navKey, pickedLang, readLook, safeLink, sayWeb } from '../src/siteLookModel.ts';
const EQ = assert.deepEqual;

const D = [{ key: 'adsPortal', look: { banner: { text: ' New  offer ', link: '/help', until: 100 }, header: [{ text: 'Docs', link: 'https://example.in/a' }, { text: 'Bad', link: 'javascript:alert(1)' }], footer: [], note: 'n', title: 't', description: '', hideFromSearch: true } }];
test('the look staff set is read; a banner ends on time; only safe links stay', () => {
  const l = readLook(D, 'adsPortal', 99)!;
  EQ(l.banner, { text: 'New offer', link: '/help' }); EQ(readLook(D, 'adsPortal', 100)!.banner, null); EQ(l.header, [{ text: 'Docs', link: 'https://example.in/a' }]); EQ(l.hideFromSearch, true);
  for (const bad of ['//evil.in', '/\\evil.in', 'http://x.in', 'data:x', 'https://u:p@x.in', 'https://x.in:8', ' /a', 5, null]) EQ(safeLink(bad), '');
  for (const none of [null, {}, [], [{ key: 'adsPortal' }], 'x', D.map(x => ({ ...x, key: 'other' }))]) EQ(readLook(none, 'adsPortal', 1), null);
  EQ(readLook([{ key: 'adsPortal', look: {} }], 'adsPortal', 1), { banner: null, header: [], footer: [], note: '', title: '', description: '', hideFromSearch: false, maker: null, tagline: null });
  EQ(brandLine(null, MAKER), 'A product of DENDO'); EQ(brandLine('-', MAKER), ''); EQ(readLook([{ key: 'adsPortal', look: { texts: { 'brand.maker': ' Made by us ' } } }], 'adsPortal', 1)!.maker, 'Made by us');
});
test('a page of the Ads Manager is a hash address', () => { EQ(here('/support'), '#/support'); EQ(here('https://example.in/a'), 'https://example.in/a'); });

test('webLanguages: only listed languages, only their words, English otherwise', () => {
  const ans = [{ key: 'adsPortal', look: { texts: { 'languages.reviewed': 'hi, xx', 'hi:web.nav.campaigns': 'कैंपेन', 'ta:web.nav.campaigns': 'x', 'hi:home.heroTitle': 'no' } } }];
  const l = readLook(ans, 'adsPortal', 0);
  assert.deepEqual(l?.langs, ['hi']); assert.deepEqual(l?.words, { 'hi:web.nav.campaigns': 'कैंपेन' });
  const store = (v: string) => ({ getItem: () => v });
  assert.equal(pickedLang(l, store('hi')), 'hi'); assert.equal(pickedLang(l, store('ta')), 'en'); assert.equal(pickedLang(null, store('hi')), 'en');
  assert.equal(sayWeb(l, 'hi', navKey('/campaigns'), 'Campaigns'), 'कैंपेन'); assert.equal(sayWeb(l, 'hi', navKey('/billing'), 'Billing'), 'Billing'); assert.equal(sayWeb(l, 'en', navKey('/campaigns'), 'Campaigns'), 'Campaigns');
  assert.equal(navKey('/'), 'web.nav.overview'); assert.equal(readLook([{ key: 'adsPortal', look: { texts: {} } }], 'adsPortal', 0)?.langs, undefined);
});
