import test from 'node:test'; import assert from 'node:assert/strict'; import { readdirSync, readFileSync } from 'node:fs';
const src = new URL('../src/', import.meta.url), read = (p: string) => readFileSync(new URL(p, src), 'utf8');
const files = (readdirSync(src, { recursive: true }) as string[]).filter(f => f.endsWith('.tsx'));
test('a list draws a video by its cover, never by the video file', () => {
  const u = read('lib/uploads.ts'); assert.match(u, /pictureOf = [^\n]*p\.mediaKind === 'video' \|\| p\.kind === 'motion' \|\| isVideoUrl\(p\.mediaUrl\) \? posterOf\(p\) : showUrl\(p\.mediaUrl\)/);
  for (const f of ['components/ContinueRow', 'components/ExploreParts', 'components/WorldWindow', 'components/PostR72', 'screens/Discover', 'screens/Hub', 'screens/Micro', 'screens/PlaceBlinks']) assert.match(read(f + '.tsx'), /pictureOf\(/, f);
  assert.match(read('screens/Social.tsx'), /const clip = \(p as any\)\.mediaKind === 'video' \|\| p\.kind === 'motion'; const uri = clip \? posterOf\(p\)/);
});
test('nobody gives a post of any kind to Media as a file again', () => {
  // products and other things that are always photos may; a post, a story or a highlight goes through pictureOf
  const photos = new Set(['screens/Hub.tsx', 'screens/Money2.tsx']);      // products
  const bad = files.flatMap(f => read(f).split('\n').filter(l => /<Media uri=\{(mediaUri|showUrl)\(\w+(\.\w+)*\.mediaUrl/.test(l) && !/isVideoUrl|VideoClip/.test(l)).map(l => f + ': ' + l.trim().slice(0, 90)));
  assert.deepEqual(bad.filter(x => !photos.has(x.split(':')[0]) && !x.startsWith('screens/Social.tsx')), []);
});
test('a kept story that is a video plays to its end; only a picture waits five seconds', () => {
  const s = read('screens/Insights.tsx'); assert.match(s, /if \(film\) return; const t = setTimeout\(next, 5000\)/); assert.match(s, /once sound onEnd=\{next\} onError=\{next\}/);
});
