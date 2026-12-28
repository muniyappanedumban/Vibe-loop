// #685: photos in Hush chats rotate, through the app's one viewer; the switch off keeps the simple viewer.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync } from 'node:fs';
import { quarter, HOME, turnedFrame } from '../src/lib/viewerGestures';
const s = readFileSync(new URL('../src/chat/media.tsx', import.meta.url), 'utf8'); const body = s.slice(s.indexOf('export function MediaViewer('), s.indexOf('export function useMediaViewer('));
test('chat opens the shared viewer only while its switch is on, never over a cover, and closes it in the background', () => {
  assert.match(body, /if \(shared\) return <SharedViewer/); assert.match(body, /source=\{media && !covered \?/); assert.match(body, /closeOnBackground: theme === 'hush'/);
  assert.match(body, /<MoModal visible=\{!!media && !covered\}/);   // the simple viewer is still there
});
test('four quarter turns come back to the start', () => { let v = HOME; for (let i = 0; i < 4; i++) v = quarter(v); assert.equal(v.r % 360, 0); assert.equal(quarter(HOME).r, 90); });
test('a turned video fills the turned screen, centred; only the viewer pays for a surface that can turn', () => {
  assert.deepEqual(turnedFrame(0, 400, 800), { position: 'absolute', left: 0, top: 0, width: 400, height: 800, transform: [{ rotate: '0deg' }] });
  assert.deepEqual(turnedFrame(90, 400, 800), { position: 'absolute', left: -200, top: 200, width: 800, height: 400, transform: [{ rotate: '90deg' }] });
  const vc = readFileSync(new URL('../src/components/VideoClip.tsx', import.meta.url), 'utf8'); assert.match(vc, /surfaceType=\{frame \|\| soft \? 'textureView' : 'surfaceView'\}/); assert.match(vc, /const soft = !!useLook\(lens\) \|\| !!paged;/);   // or a video with a look on it, or (owner's phone, 29 Dec) one of several videos in a post's row, which must slide with the row
  const users = readdirSync(new URL('../src', import.meta.url), { recursive: true }).map(String).filter(f => /\.tsx$/.test(f)).filter(f => /<VideoClip [^>]*\bpaged\b/.test(readFileSync(new URL('../src/' + f, import.meta.url), 'utf8')));
  assert.deepEqual(users, ['screens/PostMedia.tsx'], 'only the row of a post asks for it'); assert.match(readFileSync(new URL('../src/screens/PostMedia.tsx', import.meta.url), 'utf8'), /paged=\{many\}/);
});
