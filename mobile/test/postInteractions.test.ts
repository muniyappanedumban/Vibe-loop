// R44 #6 like / comment ON/OFF: one rule per post (server folds the admin master switches in), author switches OFF by default.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { canLike, canComment, controlsOn, COMMENTS_OFF } from '../src/lib/postInteractions.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (p: string) => __RFS(new URL('../src/' + p, import.meta.url), 'utf8');
test('a post is open unless the server says off', () => {
  assert.equal(canLike({}), true); assert.equal(canComment({}), true);
  assert.equal(canLike({ likesOff: true }), false); assert.equal(canComment({ commentsOff: true }), false);
});
test('the author switches show only when the admin switch is exactly true', () => {
  assert.equal(controlsOn({}), false); assert.equal(controlsOn({ postInteractionControls: 'yes' }), false); assert.equal(controlsOn({ postInteractionControls: true }), true);
});
test('every like and comment entry point asks', () => {
  const s = src('screens/Social.tsx');
  assert.match(s, /if \(isDoubleTap\(n, lastTap\.current\)\) \{[^\n]*if \(canLike\(p\)\) \{ if \(doubleTapReacts\(st\.myReacts\[p\.id\]\)\) st\.react\(p\.id, 'heart'\); setBurst\(true\)/);   // double tap: no like and no burst when likes are off
  assert.match(s, /\{canLike\(p\) \? <Pressable[^\n]*accessibilityLabel="React"/);  // card react button
  assert.match(s, /if \(!canLike\(p\)\) return; st\.react\(p\.id, 'heart'\)/);       // Flicks tap
  assert.match(s, /\.\.\.\(canLike\(p\) \? \[\{ i: mine/);                         // Flicks rail
  assert.match(s, /!canComment\(p\) \? <Text[^\n]*COMMENTS_OFF/);                   // card composer
  assert.match(src('screens/Micro.tsx'), /commentsOff \? <Text style=\{T\.small\}>\{COMMENTS_OFF\}/);   // Comments screen
  assert.equal(COMMENTS_OFF, 'Comments are turned off for this Drop');             // the server's words
});
test('account defaults for new Drops: shown only when the server says available', () => { const e = fs.readFileSync(new URL('../src/screens/Extras.tsx', import.meta.url), 'utf8'); assert.match(e, /'GET', '\/me\/post-defaults'/); assert.match(e, /if \(!d\?\.available\) return null;/); assert.match(e, /'PUT', '\/me\/post-defaults'/); });
