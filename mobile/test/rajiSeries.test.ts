// RAJI series posts (owner 28 Dec): the section lives on the pictures page, posts through the ordinary Create screen (mediaUrls), and has its page words.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { PAGES } from '../src/engines/pageWords';

const src = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');

test('the series section asks the server, shows only cards the team let through, and posts through Create', () => {
  const s = src('../src/screens/RajiPictures.tsx');
  for (const w of ["'/raji/series'", '/raji/series/${s.id}/video', 'mediaUrls: s.cards', "mode: 'story'", 'aiMade: true', "'rajiSeries'", '<RajiSeries navigation={navigation} />', 'accessibilityLabel']) assert.ok(s.includes(w), w);
  const st = src('../src/screens/Studio.tsx'); assert.ok(st.includes('route?.params?.mediaUrls') && st.includes('tray.appendRemote(ms)'));
});

test('the page words name the series with its switches', () => {
  const p = PAGES.find(x => x.route === 'RajiPictures'); assert.ok(p && p.needs?.includes('rajiSeries') && p.needs?.includes('rajiPictures'));
});
