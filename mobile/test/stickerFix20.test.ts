// Owner fault 20 Dec (realme, Make, Story/Post): fixed stickers, blank tile, empty boxes, cut-off grid, hidden voice button.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { emojiShown } from '../src/lib/layers';
const src = (p: string) => readFileSync(new URL('../src/' + p, import.meta.url), 'utf8');

test('one-letter symbols ask for the colour picture; full emojis are unchanged', () => {
  assert.equal(emojiShown('\u2708'), '\u2708\uFE0F'); assert.equal(emojiShown('\u2764'), '\u2764\uFE0F');
  const smile = String.fromCodePoint(0x1f600), thumb = String.fromCodePoint(0x1f44d, 0x1f3fd); assert.equal(emojiShown(smile), smile); assert.equal(emojiShown(thumb), thumb);
});
test('finger drag, pinch and turn are on in every Create mode, not only simple mode', () => {
  const s = src('screens/Studio.tsx');
  assert.match(s, /available\(c\.cfg\.features as any\)\) && textOk && !!local/);
  assert.match(s, /swipeOn && !simple && !touch \? swipe\.panHandlers/);   // the page swipe never steals a sticker drag
});
test('sticker rows scroll with a visible bar and room at the end; emoji tiles are white', () => {
  const t = src('components/TextStylePanel.tsx'), l = src('components/LayerEditor.tsx');
  assert.ok(!/showsHorizontalScrollIndicator=\{false\}/.test(t)); assert.match(t, /emojiShown\(e\)/); assert.match(l, /persistentScrollbar contentContainerStyle=\{\{ gap: 8, paddingVertical: vsp\(8\), paddingRight: 48/);
});
test('the nine place boxes show arrows and a label, not empty grey boxes', () => {
  const l = src('components/LayerEditor.tsx'); assert.match(l, /left: p\.x \* 44 - 5, top: p\.y \* 44 - 5/); assert.match(l, /place_it/);
});
test('the page leaves room above the Share bar for Record a voice story', () => { assert.match(src('screens/Studio.tsx'), /<Screen bottom=\{280\} noTop>/); });
test('Glow grid tiles ask for a picture the size of the tile, not 400 points', () => {
  const s = src('screens/Social.tsx'); assert.match(s, /lens=\{lensOf\(p\)\} h=\{tileSide\(\)\}/); assert.ok(!/lens=\{lensOf\(p\)\} h=\{400\}/.test(s));
});
import { dirLink, kmBetween } from '../src/lib/vibeDistance';
test('VibeMap: straight-line distance is right (Banashankari to Jayanagar about 2.6 km) and directions go to the exact named point', () => {
  const d = kmBetween({ lat: 12.9255, lng: 77.5468 }, { lat: 12.9250, lng: 77.5703 }); assert.ok(d > 2.4 && d < 2.7, String(d));
  assert.equal(kmBetween({ lat: 12.9, lng: 77.5 }, { lat: 12.9, lng: 77.5 }), 0);
  assert.equal(dirLink(12.9, 77.5, 'Polar Bear (Cafe)', true), 'geo:12.9,77.5?q=12.9,77.5(Polar%20Bear%20%20Cafe)');
  assert.match(dirLink(12.9, 77.5, 'x', false), /maps\/dir\/\?api=1&destination=12\.9,77\.5$/);
  const t = src('screens/Travel.tsx'); assert.match(t, /from_me/); assert.match(t, /me=\{me\}/);
});
test('post OPEN MAP opens our CityMap (hidden when travelMap is off), never Google', () => {
  const s = src('screens/Social.tsx'); assert.ok(!s.includes('google.com/maps')); assert.match(s, /useTravelOn\('travelMap', 'glow'\); if \(!on\) return null/); assert.match(s, /navigate\('CityMap', \{ side: 'glow', lat, lng \}\)/);
});
test('Videos: the hidden control bar does not redraw every half second (screen can go idle)', () => {
  const v = src('components/VideoControls.tsx'); assert.match(v, /if \(seen\.current\) setT\(e\.currentTime\)/); assert.match(v, /seen\.current = shown \|\| !!inline/);
});
