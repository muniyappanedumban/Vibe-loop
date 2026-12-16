// R110: Hush chat rows per design. No design on = exactly today's rows; a design only draws, it never picks the chats.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { chatRowLook } from '../src/theme/designLook';
const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
test('no design keeps the row as it is', () => { for (const d of [null, undefined] as const) assert.equal(chatRowLook(d, false), null); });
test('Saffron has an edge, Clean light is one plain list, Midnight is roomy', () => {
  for (const dark of [true, false]) { assert.equal(chatRowLook('saffron', dark)!.card.borderLeftWidth, 4); assert.equal(chatRowLook('clean', dark)!.card.marginBottom, 0); assert.equal(chatRowLook('midnight', dark)!.lines, 2); }
});
test('Stage is large, Tiles is two columns, Aura is glass', () => {
  assert.equal(chatRowLook('stage', false)!.avatar, 66); assert.equal(chatRowLook('tiles', false)!.cell!.width, '48.5%'); assert.equal(chatRowLook('aura', true)!.card.borderRadius, 30);
});
test('every layout draws the one filtered list (vault-hidden chats stay out)', () => {
  const c = src('chat/screens/Chats.tsx'); const i = c.indexOf('export function ChatList('), body = c.slice(i, c.indexOf('function ConvRow('));
  assert.match(body, /const list = st\.convs\.filter\(c => shown\(c\.id\)\)/); assert.equal((body.match(/<ConvRow /g) ?? []).length, 1); assert.match(body, /\{(list|below)\.slice\(0, drawn\)\.map\(\(c, i\) =>/);
});
test('the Tiles feed leaves out blocked people too', () => {
  const s = src('screens/Social.tsx'); const t = s.slice(s.indexOf('function TileGrid('), s.indexOf('export function Home(')); assert.match(t, /isGone\(blocked, p\) \? null : <Pressable/);
});
