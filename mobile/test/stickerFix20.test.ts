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
