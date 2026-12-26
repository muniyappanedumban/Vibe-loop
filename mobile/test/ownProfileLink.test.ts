// Found on a phone, 26 Dec: your own link opened the page others see, with Follow, Message and "Request a post" to yourself.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

test('your own profile link goes to your own page', () => {
  const s = readFileSync(new URL('../src/screens/Hub.tsx', import.meta.url), 'utf8'); const page = s.slice(s.indexOf('export function CreatorProfile('), s.indexOf('function CreatorProfileShown('));
  assert.match(page, /s\.activeId === props\.route\?\.params\?\.id/); assert.match(page, /if \(own\) props\.navigation\.popTo\('Main', \{ screen: tabAlias\('Profile'\) \}\)/); assert.match(page, /if \(own\) return/);
});

test('the shop on a profile draws the price in words, and a vouch names its writer', () => {
  const s = readFileSync(new URL('../src/screens/Hub.tsx', import.meta.url), 'utf8'); const shelf = s.slice(s.indexOf('function ShopShelf('), s.indexOf('function TaggedShelf('));
  assert.doesNotMatch(shelf, /[{$]\{?p\.price\}/); assert.match(shelf, /shelfPrice\(p\.price\)/);
  const words = new Function(`return ${s.match(/const shelfPrice = (.*);/)![1].replace('(x: any): string', '(x)')}`)();
  assert.equal(words({ amount: 14900, display: '₹149' }), '₹149'); assert.equal(words({ amount: 0, display: '₹0' }), 'Free'); assert.equal(words(undefined), '');
  assert.match(s, /\(x\.author \?\? x\.by\)\?\.handle/);
});
