import { test, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { clearViews, isNarrow, noteViews, plays, viewOf, _size } from '../src/lib/mediaView.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (f: string) => __RFS(new URL('../src/' + f, import.meta.url), 'utf8');
const link = (p: string, exp: number, sig = 'x') => `${p}?v=u&exp=${exp}&vsig=${sig}`;
const T = 1_800_000_000; beforeEach(() => clearViews());
test('view maps at any depth, and <key>View beside <key>', () => {
  noteViews({ items: [{ id: 'p', mediaUrl: '/media/a.jpg', view: { '/media/a.jpg': '/media/a.jpg?s=1' } }], sparks: [{ view: { '/media/b.png': '/media/b.png?s=2' } }], group: { photo: '/media/g.png', photoView: '/media/g.png?s=3' } }, 'A');
  assert.equal(viewOf('/media/a.jpg', 'A'), '/media/a.jpg?s=1'); assert.equal(viewOf('/media/b.png', 'A'), '/media/b.png?s=2'); assert.equal(viewOf('/media/g.png', 'A'), '/media/g.png?s=3'); assert.equal(viewOf('/media/c.jpg', 'A'), '/media/c.jpg');
});
test('another account never gets the link signed for one', () => { noteViews({ view: { '/media/a.jpg': '/media/a.jpg?s=A' } }, 'A'); for (const x of ['B', null]) { assert.equal(viewOf('/media/a.jpg', x), '/media/a.jpg'); assert.equal(isNarrow('/media/a.jpg', x), false); } assert.equal(isNarrow('/media/a.jpg', 'A'), true); assert.equal(isNarrow('/media/z.jpg', 'A'), false); });
test('a link that is still good stays, one that ends is replaced by the next answer', () => {
  const p = '/media/a.jpg', say = (s: string, now: number) => noteViews({ view: { [p]: s } }, 'A', now * 1000);
  say(link(p, T + 300, '1'), T); say(link(p, T + 600, '2'), T + 200); assert.match(viewOf(p, 'A'), /vsig=1/); say(link(p, T + 600, '2'), T + 250); assert.match(viewOf(p, 'A'), /vsig=2/);
});
test('a private picture that was just published gets the new kind of link at once', () => {
  const p = '/media/a.jpg', say = (s: string) => noteViews({ view: { [p]: s } }, 'A', T * 1000);
  say(`${p}?exp=${T + 300}&sig=own`); say(link(p, T + 600, '2')); assert.match(viewOf(p, 'A'), /vsig=2/);
});
test('only /media/ addresses and real signed strings are taken', () => { noteViews({ view: { 'https://x/a': 'y', '/media/a.jpg': '', '/media/b.jpg': null, '/media/c.jpg': '/media/c.jpg', '/media/d.jpg': 'https://elsewhere/d.jpg', '/media/e.jpg': '/media/other.jpg?s=1' }, avatar: 'x', avatarView: 5 }, 'A'); noteViews(null, 'A'); noteViews('x', 'A'); assert.equal(_size(), 0); });
test('bounded', () => { for (let i = 0; i < 2100; i++) noteViews({ view: { [`/media/${i}.jpg`]: `/media/${i}.jpg?s` } }, 'A'); assert.equal(_size(), 2000); });
test('what plays keeps its plain address', () => { for (const u of ['/media/a.mp4', '/media/a.MOV?x=1', '/media/a.m4a']) assert.equal(plays(u), true); for (const u of ['/media/a.jpg', '/media/mp4.png']) assert.equal(plays(u), false); });
test('wired: every answer of call() for the account that asked, and every player and picture of a person asks', () => {
  assert.match(src('lib/api.ts'), /if \(r\.ok\) try \{ noteViews\(data, callerId\); \}/);
  for (const f of ['lib/mediaUri.ts', 'chat/media.tsx', 'components/AudioPlayer.tsx', 'components/ProfileHero.tsx']) assert.match(src(f), /=> showUrl\(u\)/, f);
  for (const f of ['components/UI.tsx', 'chat/ui.tsx']) assert.match(src(f), /picture\(require\('\.\.\/lib\/showUrl'\)\.showUrl\(uri\), size\)/, f);
  for (const f of ['components/VideoClip.tsx', 'components/EditedMedia.tsx', 'components/ProfileHero.tsx', 'components/Blueprint.tsx', 'components/Look360.tsx', 'chat/media.tsx', 'screens/Chains.tsx', 'screens/Premieres.tsx']) assert.doesNotMatch(src(f), /useVideoPlayer\((?!clipSource\(|source, )/, f);
  assert.match(src('components/VideoClip.tsx'), /const source = React\.useMemo\(\(\) => clipSource\(uri\), \[uri\]\)/);      // once for each video: a renewed sign-in doesn't load it again
});
test('what is saved or sent is never the address to show', () => assert.doesNotMatch(src('screens/Studio.tsx') + src('screens/PostMedia.tsx'), /mediaUrl: mediaUri\(|[{,] ?url: mediaUri\(/));
