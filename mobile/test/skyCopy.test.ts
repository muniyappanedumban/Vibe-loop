import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { skyCopy, skyPacked } from '../src/lib/skyCopy.ts'; import { SKY_IN_TEXT } from '../src/lib/lexicon.ts';
test('a sentence reads as a sentence', () => {
  for (const [a, b] of [['Pick a state to see its Drops.', 'Pick a state to see its posts.'], ['Drops you watch appear here.', 'Posts you watch appear here.'],
    ['Post a Drop first — you can only boost your own Drops.', 'Share a post first — you can only boost your own posts.'], ['What your Squad sees', 'What your friends see'],
    ['Add friends to your Squad first.', 'Add friends first.'], ['Join this Hood', 'Join this local group'], ['Hood name', 'Local group name'], ['Future Drop', 'Send Later'],
    ['Place Drop sends your exact place to this chat.', 'Share Place sends your exact place to this chat.'], ['Advertise this Drop · Adforge campaign', 'Advertise this post · Ads Manager campaign'],
    ['Glow', 'Glow'], ['You have 3 Updates', 'You have 3 Updates'], ['Post', 'Post'], ['drop a pin', 'drop a pin']] as const) assert.equal(skyCopy(a), b);
});
test('no text of the app keeps a coined word, and a second pass changes nothing', () => {
  let d = JSON.parse(fs.readFileSync(new URL('../../backend/app/i18n_packs/_app_strings.json', import.meta.url), 'utf8')); d = d.strings ?? d;
  const rx = new RegExp(`\\b(${SKY_IN_TEXT.filter(w => w !== 'Nook').join('|')})\\b`);
  for (const v of Object.values(d)) if (typeof v === 'string') { const o = skyCopy(v); assert.ok(!rx.test(o), `${v} → ${o}`); assert.equal(skyCopy(o), o); assert.doesNotMatch(o, /\bPost (a|at least two|a few more) [Pp]ost|[Ff]ollow follow/); }
});
test('a translated text uses the language\'s own word', () => { assert.equal(skyPacked('इस Drop को छिपाएँ', { 'name.Post': 'पोस्ट' }), 'इस पोस्ट को छिपाएँ'); assert.equal(skyPacked('Adforge', {}), 'Ads Manager'); });
test('every text passes it at one place, only while Skyline is on', () => {
  const c = fs.readFileSync(new URL('../src/lib/config.ts', import.meta.url), 'utf8');
  assert.match(c, /skyline !== true\) return p \?\? fallback/); assert.match(c, /export const t = .*said\(/); assert.match(c, /export const useT = .*said\(/);
});
