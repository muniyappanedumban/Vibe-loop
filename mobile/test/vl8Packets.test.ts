// Three shop parts that had a server and no screen (27 Dec): the Handmade corner, a store's yes to points, an order in two packets.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const r = (f: string) => readFileSync(`src/${f}`, 'utf8');
test('the Handmade corner stands on the shop page behind its switch', () => {
  const m = r('shop/MoreParts.tsx'); for (const x of m.matchAll(/navigate\('(\w+)'/g)) assert.ok(new RegExp(`'${x[1]}'`).test(r('navigation/routes.ts')), `${x[1]} is no page`);
  assert.match(m, /function MakersCorner[\s\S]{0,120}useSwitch\('makerCorner'\)[\s\S]{0,140}'\/shop\/makers'/); assert.match(r('screens/shop/Find.tsx'), /<MakersCorner navigation=\{navigation\} \/>/);
});
test('a store says yes or no to points on its own page', () => { const m = r('shop/MoreParts.tsx'); assert.match(m, /points: useSwitch\('shopLoyalty'\)/); assert.match(m, /call\('PUT', `\$\{u\}\/loyalty`, \{ on: !pt\.v!\.loyalty \}\)/); });
test('two packets: both order pages show them, also with orderSplit off; changes need the switch', () => {
  const p = r('shop/Packets.tsx'); assert.match(r('screens/shop/Orders.tsx'), /<BuyerPackets part=\{p\} \/>/); assert.match(r('shop/StoreHome.tsx'), /<StorePackets sid=\{id\}/);
  assert.match(p, /canSplit = on && /); assert.match(p, /canCut = on && /); assert.match(p, /two && two\.state !== 'brought'/);
});
