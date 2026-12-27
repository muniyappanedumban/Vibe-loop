import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const at = (f: string) => readFileSync(`src/pages/${f}.tsx`, 'utf8'), desk = at('SwitchDesk'), all = at('UserAppSettings'), sign = at('LaunchSign');
test('both switch pages show Launch control\'s own sign, and keep none of their own', () => {
  for (const s of [desk, all]) assert.match(s, /<LaunchSign row=\{signs\[/);
  assert.match(sign, /'\/admin\/launch'/); assert.doesNotMatch(sign, /method:|localStorage/);
});
test('the sign stands only where a switch would not work now, and leads to what is missing', () => { assert.match(sign, /if \(!row\?\.blocks\) return null;/); assert.match(sign, /href=/); assert.match(desk, /signs\[r\.key\]\?\.blocks/); });
test('both lists open with 50 and can be read to the end', () => {
  for (const s of [desk, all]) { assert.match(s, /const PAGE = 50;/); assert.doesNotMatch(s, /\? 300 : 12/); }
  assert.match(desk, /setMore\(more \+ PAGE\)/); assert.match(all, /n: limit \+ PAGE/);
});
test('turning many on or off touches only the rows on the screen', () => { assert.match(all, /const bulk = [^\n]*for \(const r of these\)/); assert.match(all, /const clear = [^\n]*for \(const r of these\)/); assert.match(all, /picked = seen\.filter[^\n]*these = picked\.length \? picked : seen\.filter\(free\)/); });
