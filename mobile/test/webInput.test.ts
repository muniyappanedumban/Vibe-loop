// The web app on a computer: the wheel, the keys, Enter, rows that run sideways, the name on the browser's tab (26 Dec 2026).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { askAgain, enterSends, more, push, REST, tabName, typing, videoKey, type Push } from '../src/lib/webInput.ts';

const read = (f: string) => readFileSync(new URL('../' + f, import.meta.url), 'utf8');
/** the pages turned by a list of [time, step] */
const turns = (list: [number, number][]) => { let s: Push = REST; const out: number[] = []; for (const [t, dy] of list) { const [n, d] = push(s, dy, t); s = n; if (d) out.push(d); } return out; };

test('one notch of a mouse wheel is one video, up and down', () => {
  assert.deepEqual(turns([[1000, 100]]), [1]); assert.deepEqual(turns([[1000, -120]]), [-1]);
  assert.deepEqual(turns([[1000, 100], [2000, 100], [3000, -100]]), [1, 1, -1]);
});
test('a wheel that goes on turning goes on, one video at a time and not ten', () => {
  const ten = Array.from({ length: 10 }, (_, i) => [1000 + i * 100, 100] as [number, number]); assert.deepEqual(turns(ten), [1, 1]);      // one second of turning
});
test('one push on a trackpad is one video, also while the steps run out for a second', () => {
  const run = [2, 6, 14, 30, 52, 60, 58, 50, 44, 40, 36, 30, 27, 24, 21, 18, 16, 14, 12, 11, 9, 10, 8, 7, 6, 6, 5, 4, 4, 3, 3, 2, 2, 1, 1, 1];
  assert.deepEqual(turns(run.map((v, i) => [1000 + i * 25, v])), [1]);
  assert.deepEqual(turns([...run.map((v, i) => [1000 + i * 25, v] as [number, number]), ...run.map((v, i) => [2200 + i * 25, v] as [number, number])]), [1, 1]);      // a second push
  assert.deepEqual(turns([...run.slice(0, 12).map((v, i) => [1000 + i * 25, v] as [number, number]), [1320, -8], [1340, -30]]), [1, -1]);      // turned round at once
});
test('a finger resting on the trackpad turns nothing', () => { assert.deepEqual(turns([[1000, 1], [1020, 2], [1040, 1], [1400, 2], [1420, -1]]), []); });

test('the keys of the Videos page', () => {
  assert.deepEqual(['ArrowDown', 'PageDown', 'ArrowUp', 'PageUp', ' ', 'm', 'M'].map(videoKey), ['next', 'next', 'back', 'back', 'flip', 'sound', 'sound']);
  for (const k of ['a', 'Enter', 'Tab', 'ArrowLeft', 'Escape', 'constructor']) assert.equal(videoKey(k), null);
  const page = read('src/screens/Social.tsx'); assert.match(page, /useVideoKeys\(\{ on: focused, list: flicks, n: withAd\.length, at, still: !!stillHere, flip: /);
  const hook = read('src/lib/videoKeys.ts'); assert.match(hook, /Platform\.OS !== 'web' \|\| !o\.on\) return/); assert.match(hook, /passive: false/); assert.match(hook, /typing\(e\.target\)/); assert.match(hook, /\[aria-modal="true"\]/);
});

test('a row shows an arrow only where there is more', () => {
  assert.deepEqual(more(0, 400, 1200), [false, true]); assert.deepEqual(more(400, 400, 1200), [true, true]); assert.deepEqual(more(800, 400, 1200), [true, false]); assert.deepEqual(more(0, 400, 404), [false, false]);
  assert.match(read('src/lib/webRows.ts'), /scrollbarWidth === 'none'/);      // the Studio's timeline shows a scroll bar: no arrows over it
});

test('the browser tab says LoopVib and how many messages wait, never a page, a chat or a person', () => {
  assert.equal(tabName(0), 'LoopVib'); assert.equal(tabName(3), '(3) LoopVib'); assert.equal(tabName(140), '(99+) LoopVib');
  assert.match(read('App.tsx'), /documentTitle=\{\{ enabled: false \}\}/); assert.match(read('src/components/WebExtras.tsx'), /hushUnread\(s\.convs, vault\)/);      // the hidden vault is not counted
});

test('Enter sends; Shift + Enter and a word being put together do not', () => {
  assert.equal(enterSends({ key: 'Enter' }), true);
  for (const e of [{ key: 'Enter', shiftKey: true }, { key: 'Enter', isComposing: true }, { key: 'Enter', keyCode: 229 }, { key: 'Enter', altKey: true }, { key: 'a' }]) assert.equal(enterSends(e), false);
});

test('"Not now" to notices is remembered for 30 days', () => {
  const now = 1_800_000_000_000; assert.equal(askAgain(0, now), true); assert.equal(askAgain(NaN, now), true); assert.equal(askAgain(now - 86_400_000, now), false); assert.equal(askAgain(now - 31 * 86_400_000, now), true);
  const x = read('src/components/WebExtras.tsx'); assert.match(x, /noticesOn && ask && signedIn && !quiet\(\)/); assert.equal((x.match(/minHeight: 44/g) ?? []).length, 2);
});
test('typing belongs to the text', () => { assert.equal(typing({ tagName: 'TEXTAREA' }), true); assert.equal(typing({ tagName: 'DIV', isContentEditable: true }), true); assert.equal(typing({ tagName: 'DIV' }), false); assert.equal(typing(null), false); });

test('files for an open chat go to that chat, once, and never into a public post', async () => {
  const g = await import('../src/lib/givenFiles.ts'); const f = [{ uri: 'blob:1', name: 'a.png', mime: 'image/png', size: 5, kind: 'image' as const }]; const got: any[] = [];
  assert.equal(g.giveChat(f), false); const end = g.chatTakes(l => got.push(l)); assert.equal(g.chatOpen(), true); assert.equal(g.giveChat(f), true); assert.deepEqual(got, [f]); end(); assert.equal(g.chatOpen(), false);
  g.hold(f); assert.deepEqual(g.takeHeld(), f); assert.deepEqual(g.takeHeld(), []);
  const x = read('src/components/WebExtras.tsx'); assert.ok(x.indexOf('if (chatOpen()) { giveChat(got); return; }') < x.indexOf("navigate?.('NewPost', { dropped: true })")); assert.match(read('src/chat/useGivenFiles.ts'), /await confirm\(/);
  assert.match(read('src/lib/media.ts'), /takeHeld\(\).*toPicked\(/);      // the same limits as picked files
});
test('the chat hands its Enter key to the part that sends, and only a message with words goes', () => {
  assert.ok(/multiline=\{!hp\.enterToSend\}[^\n]*onKeyPress=\{deskEnter\(\(\) => \{ if \(txt\.trim\(\)\) send\(\); \}\)\}/.test(read('src/chat/screens/Chats.tsx')), 'on a computer Enter would only make a new line');
  assert.ok(/enterSends\(n\)\) \{ e\.preventDefault\?\.\(\); send\(\); \}/.test(read('src/lib/deskEnter.ts')), 'without preventDefault the browser adds a line, and "Enter to send" sends a second time');
});
