// Post cards cropped (owner phone fault 3, 29 Dec): the picture box follows the picture, every card type has less padding, the place and OPEN MAP share one line.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { MEDIA, mediaBox } from '../src/lib/mediaFit';
const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
test('the box is never taller than the picture, than 4:5, or than what the screen asked for; never flatter than 16:9', () => {
  assert.equal(mediaBox(360, 1600, 900, 340).height, Math.round(360 * 9 / 16), 'a wide picture: 16:9');
  assert.equal(mediaBox(360, 1600, 300, 340).height, Math.round(360 * 9 / 16), 'a banner: still 16:9, not a sliver');
  assert.equal(mediaBox(360, 1000, 1000, 340).height, 340, 'a square picture: the asked height caps it');
  assert.equal(mediaBox(360, 1000, 1000, 600).height, 360, 'a square picture with room: square');
  assert.equal(mediaBox(360, 900, 1600, 600).height, Math.round(360 * MEDIA.maxRatio), 'a tall picture: 4:5 at most');
  assert.equal(mediaBox(360, null, null, 340).height, 340, 'size not known yet: the asked height');
  assert.equal(mediaBox(360, null, null, 900).height, 450, 'size not known, a big ask: still 4:5 at most');
  assert.equal(mediaBox(0, 100, 100, 340).height, 0, 'no width yet: nothing drawn tall');
});
test('the feed picture box uses the fit, the cards lost padding, the place sits on the tags line', () => {
  const l = src('components/Lens.tsx'); assert.match(l, /fit \? mediaBox\(boxW, ar, 1, most\)\.height : most/); assert.match(l, /onLayout=\{fit \? e =>/);
  const u = src('components/UI.tsx'); assert.match(u, /card: \{ backgroundColor: C\.surface, borderRadius: R\.lg, padding: S\.md \+ 2,/);
  const s = src('screens/Social.tsx'); assert.match(s, /<Card style=\{\{ padding: 0, overflow: 'hidden', marginBottom: S\.sm,/);
  assert.match(s, /paddingHorizontal: lc \? LOOK\.cardPad : S\.md, paddingVertical: S\.sm \}\}>/); assert.match(s, /hue=\{c\.hue\} size=\{36\} \/><\/Pressable>/);
  assert.match(s, /\} fit alt=\{\(p\.media as any\)\?\.\[0\]\?\.alt\}/);
  assert.match(s, /\{placeRow \? <PlaceStrip p=\{p\} navigation=\{navigation\} inline \/> : null\}\n\s*\{p\.lat != null && p\.lng != null \? <OpenMapTag/);
  assert.doesNotMatch(s, /<\/View>\) : null\}\n\s*<PlaceStrip p=\{p\} navigation=\{navigation\} \/>/, 'no second place line under the tags');
  const t = src('screens/Travel.tsx'); assert.match(t, /minHeight: inline \? 36 : 44/); assert.match(t, /\.\.\.\(inline \? \{ flex: 1, minWidth: 150 \} : null\)/);
});
