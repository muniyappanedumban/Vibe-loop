// 28 Dec (owner GO): on a phone, the screenshot the person just took is offered to "Show RAJI my screen". OFF (features.rajiScreenShot), phone only,
// nothing is read until the person presses Ask, the listener goes away when sharing ends.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const s = readFileSync(new URL('../src/components/RajiScreen.tsx', import.meta.url), 'utf8');

test('the screenshot offer has its own switch, works only on a phone while sharing, and is cleaned up', () => {
  assert.match(s, /rajiScreenShot === true/);
  assert.match(s, /if \(!live \|\| WEB \|\| !shotOn\) return;/);
  assert.match(s, /addScreenshotListener\(async \(\) =>/); assert.match(s, /return \(\) => \{ gone = true; sub\?\.remove\(\); \};/);
  assert.match(s, /const f = fresh \?\? \(await pickMany\('gallery'/, 'the picker stays when no screenshot was taken');
  assert.match(s, /setFresh\(null\); setErr\(why\)/, 'stop forgets the offered picture');
  assert.match(s, /'Ask about the screenshot you just took'/);
  assert.ok(!/getAssetsAsync[\s\S]{0,400}fetch\(apiUrl/.test(s.slice(0, s.indexOf('const send'))), 'nothing is sent when the screenshot is taken');
});
