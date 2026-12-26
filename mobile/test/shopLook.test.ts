// The shop and help at home in the LoopVib look: look off, every page draws what it always drew.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { dayBits } from '../src/lib/shopBookRules.ts';
const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
test('the parts of a day are India\'s day, whatever the phone says', () => { const b = dayBits('2026-12-27'); assert.equal(b.day, '27'); assert.match(b.week, /Sun/); assert.match(b.month, /Dec/); });
test('every part stands behind loopLook and gives back the page\'s own drawing', () => {
  const s = src('shop/ShopLook.tsx'); assert.equal(s.match(/export function /g)!.length, 6); assert.equal(s.match(/if \(!useSwitch\('loopLook'\)\) return (children|null);/g)!.length, 6);
});
test('help at home: chips stay inside the new parts, with the same choice behind both', () => {
  const h = src('screens/HomeServices.tsx'); for (const p of ['KindTiles', 'CountStep', 'DayTiles', 'TimeTiles']) assert.match(h, new RegExp(`<${p} [^]*?<(Chip|View|ScrollView)[^]*?</${p}>`), p);
  assert.equal(h.match(/<DayTiles /g)!.length, 2); assert.equal(h.match(/planDays\(x(\.at)?, way, h\.closed\)\.slice\(0, h\.datesMost\)/g)!.length, 2);
});
test('shop front page: a door is a row or a tile, never both; closed parts have neither', () => {
  const f = src('screens/shop/Find.tsx'); const n = ['finding', 'finding && collect', 'gifts', 'print', 'parcel', 'book', 'brands', 'raji'];
  for (const k of n) { assert.ok(f.includes(`{!loop && ${k} ? <Row`), k); assert.ok(f.includes(`    ${k} && { key:`), k); }
});
