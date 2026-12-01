import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { LiveShot, handOver, takeHandOver } from '../src/lib/liveShot.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const taken = (uri = 'A') => { const l = new LiveShot(); assert.ok(l.startCapture()); l.captured(uri); return l; };

test('a filter result arriving after Retake never reaches the next photo', () => {
  const l = taken('A'); const t = l.startMagic('noir')!; l.retake(); l.startCapture(); l.captured('B');
  assert.equal(l.endMagic(t, '/media/a-noir.jpg'), false);
  assert.deepEqual(l.startSend(l.state.shot), { id: 2, uri: 'B', magicUrl: null });
});
test('the same filter picked again on the next photo: only its own result counts', () => {
  const l = taken('A'); const a = l.startMagic('noir')!; l.retake(); l.startCapture(); l.captured('B'); const b = l.startMagic('noir')!;
  assert.equal(b.uri, 'B'); assert.equal(l.endMagic(a, 'a'), false); assert.equal(l.state.magic, 'noir');
  assert.equal(l.endMagic(b, 'b'), true); assert.equal(l.startSend(l.state.shot)!.magicUrl, 'b');
});
test('Original during a filter: the late result is dropped', () => { const l = taken(); const t = l.startMagic('noir')!; l.original(); assert.equal(l.endMagic(t, 'x'), false); assert.equal(l.startSend(l.state.shot)!.magicUrl, null); });
test('Original then another filter: the first result is dropped', () => { const l = taken(); const a = l.startMagic('noir')!; l.original(); const b = l.startMagic('pop')!; assert.equal(l.endMagic(a, 'a'), false); l.endMagic(b, 'b'); assert.equal(l.startSend(l.state.shot)!.magicUrl, 'b'); });
test('nothing is sent while a filter is being made', () => { const l = taken(); const t = l.startMagic('noir')!; assert.equal(l.startSend(l.state.shot), null); l.endMagic(t, 'n'); assert.equal(l.startSend(l.state.shot)!.magicUrl, 'n'); });
test('a failed filter keeps what is on screen', () => { const l = taken(); l.endMagic(l.startMagic('noir')!, 'n'); l.endMagic(l.startMagic('pop')!, null); assert.equal(l.state.magic, null); assert.equal(l.startSend(l.state.shot)!.magicUrl, 'n'); });
test('Send tapped on a picture that has just changed sends nothing', () => { const l = taken(); const seen = l.state.shot; l.endMagic(l.startMagic('noir')!, 'n'); assert.equal(l.startSend(seen), null); assert.ok(l.startSend(l.state.shot)); });
test('two taps on Send send once; a failure can be retried', () => { const l = taken(); assert.ok(l.startSend(l.state.shot)); assert.equal(l.startSend(l.state.shot), null); l.endSend(); assert.ok(l.startSend(l.state.shot)); });
test('while sending nothing may change the photo', () => { const l = taken(); l.endMagic(l.startMagic('noir')!, 'n'); l.startSend(l.state.shot); assert.equal(l.retake(), false); l.original(); assert.equal(l.startMagic('pop'), null); assert.equal(l.state.shot!.magicUrl, 'n'); });
test('one capture at a time, none over a photo, and a failed one can be repeated', () => {
  const l = new LiveShot(); assert.ok(l.startCapture()); assert.equal(l.startCapture(), false); l.captured(null); assert.ok(l.startCapture()); l.captured('A');
  assert.equal(l.startCapture(), false); l.captured('B'); assert.equal(l.state.shot!.uri, 'A');
});
test('the screen hears every change', () => { const seen: any[] = []; const l = new LiveShot(s => seen.push(s)); l.startCapture(); l.captured('A'); l.retake(); assert.equal(seen.length, 3); assert.equal(seen[1].shot.uri, 'A'); assert.equal(seen[2].shot, null); });

// Static checks: the screens use it (not render tests).
const read = (p: string) => __RFS(new URL(p, import.meta.url), 'utf8');
test('Live Lens sends only what startSend returned and sets no photo by itself', () => {
  const src = read('../src/chat/screens/Parity.tsx'); const body = src.slice(src.indexOf('export function LiveCamera')).split(/\nexport /)[0];
  assert.equal(/setShot|setMagicUrl|setBusy/.test(body), false);
  const send = body.slice(body.indexOf('const send ='), body.indexOf('return (\n'));
  assert.match(send, /const on = live\.startSend\(cam\.shot\); if \(!on\) return;/);
  assert.equal(/(?<!on\.|cam\.)\b(shot|magicUrl)\b(?!:)/.test(send), false);
  assert.match(body, /if \(!live\.isCurrent\(t\)\) return;/);
});
test('the filter in Create goes through the tray rule', () => assert.match(read('../src/components/MagicFilters.tsx'), /if \(!tray\.swapRemote\(target,/));
test('Use for a Drop hands over exactly the picture on screen, once, and never by a uri in the route', () => {
  handOver({ uri: 'A', magicUrl: '/media/n', lens: 'warm' }); const p = takeHandOver(); assert.deepEqual(p, { uri: 'A', magicUrl: '/media/n', lens: 'warm' }); assert.equal(takeHandOver(), null);
  const src = read('../src/chat/screens/Parity.tsx'); assert.match(src, /handOver\(\{ uri: on\.uri, magicUrl: on\.magicUrl, lens \}\)/); assert.equal(/navigate\('NewPost', \{[^}]*uri/.test(src), false);
  const st = read('../src/screens/Studio.tsx'); assert.match(st, /takeHandOver\(\)/); assert.equal(/params\?\.uri|params\.uri/.test(st), false);
});
