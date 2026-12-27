// features.commentSheet (OFF): comments lie over the post or video they belong to
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { liesOver, pulledShut, sheetHeight, takesPull } from '../src/lib/commentSheet';
const src = (f: string) => readFileSync(new URL(`../${f}`, import.meta.url), 'utf8');
test('off, or opened from a link with no page behind: a page of its own, as before', () => {
  assert.equal(liesOver(false, true), false); assert.equal(liesOver(true, false), false); assert.equal(liesOver(true, true), true);
  assert.match(src('src/screens/Micro.tsx'), /if \(!liesOver\(sheet, p\.navigation\.canGoBack\(\)\)\) return <CommentsPage \{\.\.\.p\} \/>;/);
});
test('the post stays in sight, and the keyboard never covers the writing line', () => {
  assert.equal(sheetHeight(844, 47, 0), 658); for (const [h, top, up] of [[844, 47, 336], [640, 24, 280], [915, 40, 390]]) { const s = sheetHeight(h, top, up); assert.ok(s + up + top + 40 <= h && s > 200, `${h}: ${s}`); }
  const m = src('src/screens/Micro.tsx'); assert.match(m, /paddingBottom: up \}\}><Covers \/>/); assert.match(m, /up = useKeyboardLift\(sheet\)/);
});
test('a pull down closes it; a small move, a move up or to the side does not', () => {
  assert.equal(takesPull(0, 20), true); assert.equal(takesPull(30, 20), false); assert.equal(takesPull(0, -30), false); assert.equal(takesPull(0, 5), false);
  assert.equal(pulledShut(80, 0), true); assert.equal(pulledShut(20, 1.2), true); assert.equal(pulledShut(30, 0.2), false);
});
test('App.tsx lays only the comments over the page, and only while the switch is on', () => {
  const a = src('App.tsx'); assert.match(a, /const overPage = useSwitch\('commentSheet'\)/); assert.match(a, /k === 'Comments' && overPage \? \{ options: OVER_PAGE \} : \{\}/); assert.equal(a.match(/OVER_PAGE/g)!.length, 2);
});
