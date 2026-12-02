// R90: emoji library sections in the reaction picker. OFF by default (features.emojiSections === true).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const src = readFileSync(new URL('../src/components/ReactionSheet.tsx', import.meta.url), 'utf8');
// the pure filter, copied from the source so the test doesn't load react-native
const body = src.slice(src.indexOf('export function inSection'), src.indexOf('const s = StyleSheet'));
const inSection = new Function(body.replace(/^export function inSection<[^>]+>\(all: T\[\], cat: string, q: string\): T\[\]/, 'return function (all, cat, q)'))() as (a: any[], c: string, q: string) => any[];
const all = [{ name: 'grin', category: 'Joy' }, { name: 'heart', category: 'Love' }, { name: 'beam', category: 'Joy' }];
test('a section keeps only its own emoji; All keeps everything', () => {
  assert.deepEqual(inSection(all, 'Joy', '').map(m => m.name), ['grin', 'beam']);
  assert.equal(inSection(all, 'All', '').length, 3);
});
test('search works inside the chosen section', () => {
  assert.deepEqual(inSection(all, 'Joy', 'be').map(m => m.name), ['beam']);
  assert.deepEqual(inSection(all, 'Love', 'grin'), []);
});
test('sections are behind emojiSections === true and fall back to All when off', () => {
  assert.match(src, /emojiSections === true/); assert.match(src, /sectionsOn \? cat : 'All'/);
});

test('chips use theme tokens (readable in Dark/Black) and section names go through $t', () => {
  const chip = src.slice(src.indexOf('  chip: {'), src.indexOf('  chipOn:'));
  assert.doesNotMatch(chip, /#[0-9A-Fa-f]{3,6}/); assert.match(chip, /backgroundColor: C\.surface/);
  assert.match(src, /catLabel\(c\)/); assert.match(src, /\$t\("app\.components\.ReactionSheet\.cat_joy", "Joy"\)/);
});

test('the whole reaction sheet uses theme tokens: no hex colour left (Dark/Black readable)', () => {
  assert.doesNotMatch(src, /#[0-9A-Fa-f]{3,8}\b['"]/);   // the backdrop scrim stays rgba black, which reads on both themes
  assert.match(src, /placeholderTextColor=\{C\.inkSoft\}/); assert.match(src, /backgroundColor: C\.track, color: C\.ink/);
});

test('the search box and section chips keep their height above the long list (R94 shot 2 Dec: both were squashed)', () => {
  assert.match(src, /flexGrow: 0, flexShrink: 0, minHeight: 36/); assert.match(src, /search: \{ height: 44, flexShrink: 0,/);
});
