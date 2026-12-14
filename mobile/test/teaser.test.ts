// L1384 teaser: the highlights' picks joined by the existing cutroom job, behind autoTeaser (OFF) and videoRender.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { teaserClips, TEASER_MOST_SEC } from '../src/lib/teaser.ts';

test('two or three picks in time order, inside cutroom limits, never longer than the teaser length', () => {
  const t = teaserClips([{ at: 70, until: 95 }, { at: 10, until: 30 }, { at: 40, until: 60 }, { at: 100, until: 120 }], '/media/abc.mp4')!;
  assert.deepEqual(t.map(c => c.start), [10, 40, 70]);                                   // time order, at most three
  assert.ok(t.every(c => c.mediaUrl === '/media/abc.mp4' && c.end > c.start));
  assert.ok(t.reduce((s, c) => s + c.end - c.start, 0) <= TEASER_MOST_SEC + 0.01);
});

test('the liveliest three are kept, then put in time order', () => {
  const t = teaserClips([{ at: 0, until: 10, energy: 0.1 }, { at: 20, until: 30, energy: 0.9 }, { at: 40, until: 50, energy: 0.2 }, { at: 60, until: 70, energy: 0.8 }], '/media/a.mp4')!;
  assert.deepEqual(t.map(c => c.start), [20, 40, 60]);
});

test('no teaser from fewer than two usable picks, a pick past 600 s, or a foreign url', () => {
  assert.equal(teaserClips([{ at: 1, until: 20 }], '/media/a.mp4'), null);
  assert.equal(teaserClips([{ at: 1, until: 20 }, { at: 590, until: 620 }], '/media/a.mp4'), null);   // cutroom stops at 600 s
  assert.equal(teaserClips([{ at: 1, until: 20 }, { at: 30, until: 40 }], 'https://x/y.mp4'), null);
  assert.equal(teaserClips([{ at: 1, until: 20 }, { at: 30, until: 40 }], '/media/../x'), null);
});

test('OFF unless autoTeaser and videoRender; the result opens as a new Drop, never posted by itself', () => {
  const ts = readFileSync(new URL('../src/components/TimelineSync.tsx', import.meta.url), 'utf8');
  assert.match(ts, /\.autoTeaser === true && \(x\.cfg\.features as any\)\.videoRender === true/);
  assert.match(ts, /call<\{ id: string; status: string \}>\('POST', '\/cutroom\/jobs', \{ clips \}\)/);
  assert.match(ts, /onTeaser\?\.\(teaser\.url!\)/); assert.doesNotMatch(ts, /'POST', '\/posts'/);
  const np = readFileSync(new URL('../src/screens/Studio.tsx', import.meta.url), 'utf8');
  assert.match(np, /\/\^\\\/media\\\/\[\\w\.-\]\+\$\/\.test\(fromTeaser\.url\)/);
});
