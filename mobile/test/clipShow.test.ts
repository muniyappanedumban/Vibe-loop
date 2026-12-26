import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { ahead, capAt, drawAgain, goOnAt, running } from '../src/lib/clipShow';
const src = (f: string) => readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');
const caps = [{ at: 4, id: 'b' }, { at: 0, until: 3, id: 'hook' }, { at: 4, id: 'same second' }, { at: 9.5, id: 'c' }];
/** The rule as it stood in the player before. */
const before = (t: number) => [...caps].filter(c => c.at <= t).sort((a, b) => b.at - a.at).find((c, i) => i === 0 && !(typeof (c as any).until === 'number' && t >= (c as any).until));
test('the caption at every second is the one it always was', () => { for (let t = -1; t < 12; t += 0.1) assert.equal(capAt(caps, t), before(t), String(t)); assert.equal(capAt([], 3), undefined); });
test('a video is drawn again only when a person would see a difference', () => {
  let shown = 0, draws = 0; for (let t = 0; t <= 12; t += 0.2) if (drawAgain(caps, shown, t, false)) { shown = t; draws++; }
  assert.equal(draws, 3);      // the hook goes, the next caption, the last one; it was 60 drawings
  shown = 0; draws = 0; for (let t = 0.2; t <= 12; t += 0.2) if (drawAgain(caps, shown, t, true)) { shown = t; draws++; } assert.ok(draws >= 59);      // the bar moves every time
  assert.ok(drawAgain([{ at: 2 }], 0, 5.2, false));      // a caption added while it plays (the maker) shows at the next look
});
test('running is the video itself, not a jump', () => { assert.ok(running(1, 1.2) && running(1, 1.4)); assert.ok(!running(1, 1) && !running(0, 12) && !running(8, 0)); });
test('the video being watched gets the line, its neighbours only a start', () => {
  assert.deepEqual(ahead(false, false, false), { preferredForwardBufferDuration: 4, minBufferForPlayback: 1 });
  assert.deepEqual([ahead(true, false, false), ahead(true, true, false)], [{ preferredForwardBufferDuration: 20, minBufferForPlayback: 1 }, { preferredForwardBufferDuration: 20, minBufferForPlayback: 2 }]);
  assert.equal(ahead(true, true, true).preferredForwardBufferDuration, 0);
});
test('back from another page a video goes on where it was, another video begins', () => { assert.equal(goOnAt({ uri: 'a', at: 12.4 }, 'a'), 12.4); for (const s of [null, undefined, { uri: 'b', at: 12 }, { uri: 'a', at: 0.3 }]) assert.equal(goOnAt(s, 'a'), null); });
test('wired: the cover until the first frame, never on a one-time video; scrolled away it starts anew', () => {
  const c = src('components/VideoClip.tsx');
  assert.match(c, /poster && !wait\.shown \? <ClipCover uri=\{poster\}/); assert.match(c, /if \(at === 'far'\) spot\.current = null/); assert.match(c, /useRef<number \| null>\(once \? null : goOnAt/);
  assert.match(c, /runs > 1\) \{ ran\.current = true; wait\.tell\('frame'\)/);      // it goes when the video runs, even if the phone never tells of a first frame
  assert.match(src('components/VideoWait.tsx'), /pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants"/);
});
