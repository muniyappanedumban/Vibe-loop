import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as K from '../src/lib/seek.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const read = (p: string) => __RFS(new URL(p, import.meta.url), 'utf8');

test('no bar until the length is known', () => { for (const d of [0, NaN, Infinity, -1, undefined, null, '9']) assert.equal(K.range(d), null); assert.deepEqual(K.range(45), { a: 0, b: 45 }); });
test('trim: only the trimmed part, never past the real end', () => {
  assert.deepEqual(K.range(60, 10, 20), { a: 10, b: 20 }); assert.deepEqual(K.range(15, 10, 20), { a: 10, b: 15 });
  assert.deepEqual(K.range(60, 10, 0), { a: 10, b: 60 });      // a start without an end
  assert.deepEqual(K.range(60, 20, 10), { a: 20, b: 60 }); assert.equal(K.range(5, 10, 20), null); assert.deepEqual(K.range(5, 10, 0), { a: 0, b: 5 });
});
test('seeking never reaches trimmed footage or the last instant', () => {
  const r = { a: 10, b: 20 };
  for (const t of [-5, 0, 9.99]) assert.equal(K.clampTo(r, t), 10);
  for (const t of [19.95, 20, 99]) assert.equal(K.clampTo(r, t), 19.9);
  assert.equal(K.clampTo(r, NaN), 10); assert.equal(K.clampTo(r, 15), 15);
});
test('drag: left to right, ends clamped, zero width safe', () => {
  const r = { a: 10, b: 20 };
  assert.equal(K.timeAt(r, 0, 200), 10); assert.equal(K.timeAt(r, 100, 200), 15); assert.equal(K.timeAt(r, 200, 200), 19.9); assert.equal(K.timeAt(r, 900, 200), 19.9); assert.equal(K.timeAt(r, -50, 200), 10); assert.equal(K.timeAt(r, 50, 0), 10);
  assert.ok(K.timeAt(r, 150, 200) > K.timeAt(r, 50, 200)); assert.doesNotMatch(read('../src/components/SeekBar.tsx') + read('../src/lib/seek.ts'), /isRTL/); assert.match(read('../src/components/SeekBar.tsx'), /direction: 'ltr'/);
});
test('5 s steps, at both ends', () => { const r = { a: 10, b: 20 }; assert.equal(K.stepBy(r, 12, 1), 17); assert.equal(K.stepBy(r, 12, -1), 10); assert.equal(K.stepBy(r, 18, 1), 19.9); assert.equal(K.stepBy(r, 10, -1), 10); });
test('time shown is inside the trim', () => {
  assert.equal(K.label({ a: 10, b: 55 }, 22.9), '0:12 of 0:45'); assert.equal(K.label({ a: 10, b: 55 }, 0), '0:00 of 0:45'); assert.equal(K.label({ a: 0, b: 3725 }, 3600), '1:00:00 of 1:02:05');
  assert.equal(K.frac({ a: 10, b: 20 }, 15), 0.5); assert.equal(K.frac({ a: 10, b: 20 }, 99), 1); assert.equal(K.frac({ a: 10, b: 20 }, NaN), 0);
});
test('after letting go, old reports are ignored until the player is near or 1 s', () => { assert.equal(K.settled(40, 12, 100), false); assert.equal(K.settled(40, 39.7, 100), true); assert.equal(K.settled(40, 12, 1000), true); });
// Read from the source: these screens can't be rendered in node.
const clip = read('../src/components/VideoClip.tsx'), bar = read('../src/components/SeekBar.tsx');
test('a clip without seek is as today: no bar, speaker at 64 and quality at 108', () => {
  assert.match(clip, /seek = false/); assert.match(clip, /\{seek && !once \? <SeekBar /); assert.match(clip, /snd: \{ position: 'absolute', right: 14, top: 64,/); assert.match(clip, /top: ctlTop == null \? 108 : ctlTop \+ 44/); assert.match(clip, /\{ top: \(ctlTop \?\? \(low \? 14 : 64\)\) - 4 \}/);
});
test('paused goes through the one playing value, and telemetry does not see it', () => {
  assert.match(clip, /const wants = autoPlay && active && fg; const playing = wants && !paused && !flick\?\.paused;/);
  assert.match(clip, /if \(!sound \|\| !wants \|\| once\) return;/); assert.match(clip, /\}, \[player, wants, sound\]\);/);
  assert.match(clip, /useEffect\(\(\) => \{ setPaused\(false\); \}, \[uri, active\]\);/);
});
test('the bar takes its own touches, seeks on release only, and is adjustable', () => {
  for (const k of ['onStartShouldSetPanResponder: () => true', 'onPanResponderTerminationRequest: () => false']) assert.ok(bar.includes(k), k);
  assert.equal(bar.match(/player\.currentTime =/g)!.length, 1); assert.doesNotMatch(bar.slice(bar.indexOf('onPanResponderMove'), bar.indexOf('onPanResponderRelease')), /currentTime|\.to\(/);
  assert.match(bar, /accessibilityRole="adjustable"/); assert.match(bar, /'increment'/); assert.match(bar, /height: 44/);
});
test('one bar, never on a one-time clip, with its ends from trimOf', () => {
  assert.equal(clip.match(/<SeekBar /g)!.length, 1); assert.match(clip, /const tr = trimOf\(e\);/); assert.match(clip, /<SeekBar key=\{uri\} player=\{player\} t=\{t\} trim=\{tr\}/); assert.match(bar, /K\.range\(dur, trim\?\.a, trim\?\.b\)/);
  assert.doesNotMatch(bar, /trimStart|trimEnd/); assert.equal(clip.match(/accessibilityRole="adjustable"/), null);
});
test('a screen reader is not told the time every second', () => {
  assert.equal(K.spoken(null, 3, false), 3); assert.equal(K.spoken(3, 4, false), 3); assert.equal(K.spoken(3, 13, false), 13);
  assert.equal(K.spoken(3, 4, true), 4); assert.equal(K.spoken(20, 1, false), 1);   // paused or moved; looped back
});
test('the bar and the loop agree about the trim', async () => {
  const { trimOf } = await import('../src/lib/trim.ts');
  for (const [a, b] of [[10, 20], [10, 0], [20, 10], [0, 20], [0, 0], [10, 60]]) {
    const t = trimOf({ trimStart: a, trimEnd: b }), r = K.range(60, a, b)!; assert.equal(r.a, t?.a ?? 0); assert.equal(r.b, t?.b || 60); assert.deepEqual(K.range(60, t?.a, t?.b), r);
  }
  assert.match(clip, /addListener\('playToEnd'[^\n]*if \(playing\) player\.play\(\)/);   // a paused clip isn't restarted
});

test('statistics: a seek or a pause is not a stall, a paused start is not a sample', () => {
  const s = new K.PlaySample(0); s.loading(10); s.playing(300); s.playing(900); s.loading(1000); assert.deepEqual(s.result(), { started: 300, stalls: 1 });
  s.seeked(5000); s.loading(5100); s.loading(6999); assert.equal(s.stalls, 1); s.loading(7000); assert.equal(s.stalls, 2);
  s.pause(true); s.loading(20000); assert.equal(s.stalls, 2); s.pause(false); s.loading(20001); assert.equal(s.stalls, 3);
  const d = new K.PlaySample(0); d.pause(true); d.pause(false); d.playing(50); assert.equal(d.result(), null); assert.equal(new K.PlaySample(0).result(), null);
});
test('statistics: back in the app while paused is not a sample', () => { const s = new K.PlaySample(0, true); s.loading(5); s.pause(false); s.playing(60000); s.loading(61000); assert.equal(s.result(), null); });
test('another quality goes on from the place asked for', () => {
  const l = new K.SeekLink(); l.asked(40, 0); assert.equal(l.switching(12, 100), 40);   // the player hasn't got there yet
  assert.equal(l.switching(0, 200), 40);                                                // again before it is ready: the first place
  l.reset(); assert.equal(l.switching(13, 5000), 13); l.reset(); assert.equal(l.switching(NaN, 9000), 0);
  l.reset(); l.asked(40, 0); assert.equal(l.switching(12, 2000), 12);                   // an old request is over
  const n = new K.SeekLink(); n.switching(30, 0); assert.equal(n.switching(0, 5000), 30);   // nothing asked for: still the first place
  const m = new K.SeekLink(); m.switching(30, 0); assert.equal(m.switching(7, K.BACK_MS), 7);   // so is an old switch
});
test('ready: set again until it is there, at most 3 times and 15 s', () => {
  const mk = () => { const l = new K.SeekLink(); l.switching(30, 0); return l; };
  assert.equal(new K.SeekLink().ready(60, 0, 0), null);
  let l = mk(); for (const d of [0, NaN, undefined]) assert.equal(l.ready(d, 0, 10), null); assert.deepEqual([1, 2, 3, 4].map(() => l.ready(60, 0, 500)), [30, 30, 30, null]);   // a stale report doesn't use it up
  l = mk(); assert.equal(l.ready(60, 30.2, 500), null); assert.equal(l.ready(60, 0, 600), null);          // there: done, no needless seek
  l = mk(); assert.equal(l.ready(60, 32.4, 2000), null); assert.equal(l.ready(60, 0, 2100), null);        // there and played on
  l = mk(); assert.equal(l.ready(60, 35, 2000), 30); l = mk(); assert.equal(l.ready(60, 34, 2000, 2), null); l = mk(); assert.equal(l.ready(60, 29.3, 0), 30);
  l = mk(); assert.equal(l.ready(60, 0, K.BACK_MS), null); assert.equal(l.ready(60, 0, 100), null);       // a rebuffer a minute later changes nothing
  l = mk(); l.ready(60, 0, 100); l.ready(60, 0, 200); l.asked(25, 14000); assert.deepEqual([1, 2, 3, 4].map(() => l.ready(60, 0, 20000)), [25, 25, 25, null]);   // a seek while loading wins and starts again
  l = mk(); l.reset(); assert.equal(l.ready(60, 0, 1), null);
});
test('the clip and the bar use them (read from the source)', () => {
  assert.match(clip, /if \(playing\) player\.play\(\); else player\.pause\(\);/); assert.match(clip, /const at = seek \? link\.current\.switching\(now, Date\.now\(\)\) : now;/);
  assert.match(clip, /if \(!seek\) return; let sub: any; try \{ sub = player\.addListener\('statusChange'/); assert.match(clip, /link\.current\.ready\(player\.duration, player\.currentTime, Date\.now\(\), speedNow\.current\)/); assert.match(clip, /new PlaySample\(Date\.now\(\), pausedNow\.current\)/); assert.match(clip, /pausedNow\.current = paused;/);
  assert.match(clip, /onPaused=\{pauseBy\} onSeek=\{seekBy\}/); assert.match(clip, /sample\.current\?\.pause\(p\); setPaused\(p\)/); assert.match(clip, /sample\.current\?\.seeked\(Date\.now\(\)\); link\.current\.asked\(at, Date\.now\(\)\)/);
  assert.match(bar, /onSeek\?\.\(c\); try \{ player\.currentTime = c/); assert.match(bar, /\['sourceLoad', 'statusChange'\]/); assert.match(bar, /if \(Number\.isFinite\(d\) && d > 0\) known\.current = d/); assert.match(bar, /if \(!r\) setHold\(null\)/);
  assert.match(bar, /bottom = 16/);   // captions are drawn from 70
});
test('start again and volume: behind an OFF switch, only where the seek bar is', () => {
  assert.deepEqual([1, 0.6, 0.3, 0.5].map(K.nextLevel), [0.6, 0.3, 1, 1]);
  const c = read('../src/components/VideoClip.tsx');
  assert.match(c, /videoControls === true\) && seek && !once/); assert.match(c, /const at = tr\?\.a \?\? 0; seekBy\(at\)/);   // never before the author's trim
  assert.match(read('../../backend/app/config_resolver.py'), /BASE\["features"\]\["videoControls"\] = False/);
});

test('on the web the keyboard works the bar that played last: space or k plays and pauses, the arrow keys step; fields keep their keys', () => {
  const src = readFileSync(new URL('../src/components/SeekBar.tsx', import.meta.url), 'utf8');
  assert.match(src, /let keysTo: object \| null = null;/);
  assert.match(src, /if \(Platform\.OS !== 'web' \|\| typeof window === 'undefined'\) return;/);
  assert.match(src, /if \(keysTo !== me\.current\) return;/);
  assert.match(src, /tag === 'input' \|\| tag === 'textarea' \|\| tag === 'select' \|\| el\?\.isContentEditable\) return;/);
  assert.match(src, /if \(e\.key === ' ' \|\| e\.key === 'k'\) \{ e\.preventDefault\(\); c\.onPaused\(!c\.paused\); \}/);
  assert.match(src, /c\.to\(K\.stepBy\(c\.r, c\.t, e\.key === 'ArrowRight' \? 1 : -1\)\)/);
  assert.match(src, /useEffect\(\(\) => \{ if \(!paused\) keysTo = me\.current; \}, \[paused\]\);/);
  assert.match(src, /\$t\('app\.components\.SeekBar\.play', 'Play'\) : \$t\('app\.components\.SeekBar\.pause', 'Pause'\)/);
});
