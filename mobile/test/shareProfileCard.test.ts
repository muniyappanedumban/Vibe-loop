// R95: share-profile card on Glow Profile, OFF unless features.shareProfileCard is on.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const rd = (p: string) => readFileSync(new URL('../' + p, import.meta.url), 'utf8');
test('Profile shows the card only behind the switch, after a tap', () => {
  const s = rd('src/screens/Money.tsx');
  assert.match(s, /shareProfileCard === true/); assert.match(s, /shareCardOn && showShare \? <ShareProfileCard/);
});
test('the card shares the same public profile link as the Hush ID card', () => {
  const s = rd('src/components/ShareProfileCard.tsx');
  assert.match(s, /const link = profileLink\(handle\)/); assert.match(s, /<QRCode value=\{link\}/); assert.match(s, /Share\.share\(\{ message: shareMessage\(name, link\) \}\)/);
  assert.doesNotMatch(s, /#[0-9A-Fa-f]{3,8}\b['"]/);
});
