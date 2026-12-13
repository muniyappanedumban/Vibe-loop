import { test } from 'node:test';
import assert from 'node:assert/strict';
import { lineText, ownLimit, toolsBody, type MagicTool } from '../src/magicAdmin.ts';

const t = (o: Partial<MagicTool> = {}): MagicTool => ({ posts: true, blinks: true, chat: false, ads: true, videos: false, perDay: 20, feature: 'magicFilters', on: false, ready: true, canVideo: false, counted: true, ...o });
test('only changed tools are sent, and videos only where the tool can do them', () => {
  assert.deepEqual(toolsBody({ filters: t(), erase: t({ canVideo: true, videos: true }) }, ['filters']), { filters: { posts: true, blinks: true, chat: false, ads: true, perDay: 20 } });
  assert.equal((toolsBody({ erase: t({ canVideo: true, videos: true }) }, ['erase']).erase as { videos?: boolean }).videos, true);
});
test('an empty own limit is the usual one; a bad one is refused', () => { assert.equal(ownLimit(' '), null); assert.equal(ownLimit('0'), 0); assert.equal(ownLimit('7'), 7); assert.equal(ownLimit('-1'), undefined); assert.equal(ownLimit('2.5'), undefined); });
test('a price that is not on sale says nobody pays', () => { const l = { id: 'a', code: 'x', on: false, price: 0, slab: false }; assert.match(lineText(l), /nobody pays/); assert.equal(lineText({ ...l, on: true, price: 250 }), '₹2.50 each'); });
