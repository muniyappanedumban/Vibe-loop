// V3: every mood in the library has its own movement, and the place is off by default.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { toneOf } from '../src/chat/toneRule'; import { BUBBLEMOJI } from '../src/chat/bubblemoji';
test('each mood moves its own way; an unknown one still has a movement', () => {
  const cats = [...new Set(BUBBLEMOJI.map(b => b.category))]; assert.equal(new Set(cats.map(toneOf)).size, cats.length); assert.equal(toneOf(undefined), 'pop');
  assert.equal(BUBBLEMOJI[41].id, 42);   // ToneMoji looks an emoji up by id - 1
});
test('off until the admin turns it on', () => { const c = JSON.parse(readFileSync(new URL('../src/lib/motionCatalogue.json', import.meta.url), 'utf8')); assert.equal(c.find((r: any) => r.key === 'hush.r72_hush_messages_emoji_only_big_settle').default, false); });
