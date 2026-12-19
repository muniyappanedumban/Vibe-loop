// Post cards (17 Dec 2026, postCards, OFF): the 9 looks, drawn from the same data.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { CARD, CARD_LOOKS, cardOps, looksFor, styleFor, WORD_STYLES, type CardIn } from '../src/lib/postCard.ts';

const who = { name: 'Riya Sharma', handle: '@riya', mark: true, photo: 0 }; const old = { who: { name: 'Zoya Khan', handle: 'zoya', mark: false }, words: 'We open at nine on Monday', date: '3 Dec 2026', pic: 5 };
const make = (n: number, quoted: boolean, words = 'Our new shop is open today. Come and see it!'): CardIn => ({ who, words, pics: [1, 2, 3, 4].slice(0, n), quote: quoted ? old : null, before: 'Before', now: 'Now' });
const texts = (o: any[]) => o.filter(x => x.t === 'text').map(x => x.text).join(' ');

test('nine looks; three of them only with what they need', () => {
  assert.equal(CARD_LOOKS.length, 9); assert.deepEqual(looksFor({ pics: [1], quote: old }), CARD_LOOKS);
  assert.deepEqual(looksFor({ pics: [], quote: null }), CARD_LOOKS.filter(l => l !== 'photo' && l !== 'words' && l !== 'then'));
});
test('every look: our name and logo once, the real name, handle and mark, all pictures, and nothing under the story buttons or cut at the sides', () => {
  for (const words of ['Hi', 'Our new shop is open today. Come and see it!', 'नमस्ते दोस्तों, हमारी नई दुकान आज खुल गई है। '.repeat(5).slice(0, 280), 'word '.repeat(56)]) for (const n of [0, 1, 2, 3, 4]) for (const quoted of [false, true]) for (const look of looksFor({ pics: make(n, quoted).pics, quote: quoted ? old : null })) {
    const ops: any[] = cardOps(look, make(n, quoted, words)), at = `${look} ${n} ${quoted} ${words.length}`;
    assert.equal(ops.filter(o => o.t === 'brand').length, 1, at); assert.equal(ops.filter(o => o.text === 'LoopVib').length, 1, at);
    assert.match(texts(ops), /Riya Sharma/, at); assert.match(texts(ops), /(^|\s)@riya/, at); if (quoted) assert.match(texts(ops), /Zoya Khan.*@zoya/, at);
    for (let i = 1; i <= n; i++) assert.equal(ops.filter(o => o.t === 'photo' && o.n === i).length, 1, `${at} picture ${i}`);
    for (const o of ops) if (o.t === 'text' || (o.t === 'photo' && o.w < CARD.w)) {
      const top = o.t === 'text' ? o.y - o.size : o.y, end = o.t === 'text' ? o.y : o.y + o.h; assert.ok(top >= 100 && end <= 592, `${at}: ${JSON.stringify(o)}`);
      if (o.t === 'photo') assert.ok(o.x >= 40 && o.x + o.w <= 360 && o.w > 20 && o.h > 20, `${at}: ${JSON.stringify(o)}`);
    }
  }
});
test('short words are whole, and no mark is drawn without one', () => {
  for (const look of CARD_LOOKS) assert.ok(texts(cardOps(look, make(2, true))).includes('see it!'), look);
  const n = (mark: boolean) => cardOps('clean', { ...make(0, false), who: { ...who, mark } }).filter(o => o.t === 'path').length; assert.equal(n(true), 1); assert.equal(n(false), 0);
});
test('no green in any look', () => {
  for (const look of CARD_LOOKS) for (const o of cardOps(look, make(2, true)) as any[]) for (const c of [o.fill, o.stroke]) if (c && c !== 'none') { const [r, g, b] = [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16)); assert.ok(!(g > r + 12 && g > b + 12), `${look} ${c}`); }
});
test('wired: behind its switch, the real data from the server, the story keeps the post it carries', () => {
  const r = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
  assert.match(r('screens/Studio.tsx'), /mode === 'story' && cardsOn/); assert.match(r('screens/StoryMaker.tsx'), /if \(card && cardOn\)/); assert.match(r('screens/PostMedia.tsx'), /<ShareToStory p=\{p\}/);
  const c = r('components/PostCard.tsx'); assert.match(c, /cardOf: post\.id/); assert.match(c, /'\/sparks\/cards\/me'/); assert.match(r('screens/Social.tsx'), /card\?\.of \? <Pressable onPress=\{\(\) => navigation\.navigate\('PostDetail'/);
});
test('words on the photo: each word style draws them whole; the suggested one is one we have; the filter never touches words, name or photo of the person', () => {
  for (const style of WORD_STYLES) { const o: any[] = cardOps('words', { ...make(1, false), style }); assert.ok(texts(o).includes('see it!'), style); assert.ok(o.findIndex(x => x.t === 'photo' && x.n === 1) < o.findIndex(x => x.t === 'text')); }
  for (const f of [null, 'noir', 'golden', 'neon', 'comic', 'a new one']) assert.ok(WORD_STYLES.includes(styleFor(f))); const kinds = new Set(['noir', 'golden', 'neon', 'comic'].map(styleFor)); assert.equal(kinds.size, 4);
  const c = readFileSync(new URL('../src/components/PostCard.tsx', import.meta.url), 'utf8'); assert.equal(c.split('shownAs(u)').length - 1, 2); assert.match(c, /person\(post, post\.face\)/); assert.match(c, /here\(r\.view\?\.\[r\.url\] \?\? r\.url\)/);
});
