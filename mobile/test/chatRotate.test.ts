// #685: photos in Hush chats rotate, through the app's one viewer; the switch off keeps the simple viewer.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { quarter, HOME } from '../src/lib/viewerGestures';
const s = readFileSync(new URL('../src/chat/media.tsx', import.meta.url), 'utf8'); const body = s.slice(s.indexOf('export function MediaViewer('), s.indexOf('export function useMediaViewer('));
test('chat opens the shared viewer only while its switch is on, never over a cover, and closes it in the background', () => {
  assert.match(body, /if \(shared\) return <SharedViewer/); assert.match(body, /source=\{media && !covered \?/); assert.match(body, /closeOnBackground: theme === 'hush'/);
  assert.match(body, /<MoModal visible=\{!!media && !covered\}/);   // the simple viewer is still there
});
test('four quarter turns come back to the start', () => { let v = HOME; for (let i = 0; i < 4; i++) v = quarter(v); assert.equal(v.r % 360, 0); assert.equal(quarter(HOME).r, 90); });
