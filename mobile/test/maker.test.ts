// Design maker + Story maker: the pure rules for a pasted link and the "left today" line.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { looksLikeLink, fit, posterLines, storyText, leftLine, canMake } from '../src/lib/maker';
import type { LinkRead, MakerStatus } from '../src/lib/maker';

const R: LinkRead = { title: 'Monsoon trek in Munnar: a three day plan for first timers', about: 'Three days in the hills. What to pack. Where to stay.',
  points: ['Three days in the hills.', 'What to pack.', 'Where to stay.'], site: 'Example Travel', source: 'https://blog.example.com/p', credit: 'Source: Example Travel' };
const S = (o: Partial<MakerStatus>): MakerStatus => ({ on: true, usedToday: 0, freePerDay: 5, freeLeft: 5, unlimited: false, paid: false, nextPaise: 0, ads: false, ...o });

test('a link must be a web address', () => {
  assert.equal(looksLikeLink(' https://youtube.com/shorts/abc '), true); assert.equal(looksLikeLink('http://a.in/x?y=1'), true);
  for (const bad of ['youtube.com/x', 'ftp://a.in/x', 'https://nodot', 'https://a.in/x y', '']) assert.equal(looksLikeLink(bad), false);
});

test('text is cut at a word and fits the poster lines', () => {
  assert.equal(fit('Monsoon trek in Munnar: a three day plan', 24), 'Monsoon trek in Munnar');
  const p = posterLines(R); assert.ok(p.title.length <= 40 && p.detail.length <= 40 && p.from.length <= 40);
  assert.equal(p.title, 'Monsoon trek in Munnar: a three day plan'); assert.equal(p.detail, 'Three days in the hills.'); assert.equal(p.from, 'Source: Example Travel');
  assert.deepEqual(posterLines({ ...R, title: null, points: [], about: 'Only words' }), { title: 'Only words', detail: '', from: 'Source: Example Travel' });
});

test('a story keeps the source on its own line and stays inside 200', () => {
  const t = storyText({ ...R, points: Array(3).fill('A long point that goes on and on about the hills and the rain and the tea. ') });
  assert.ok(t.length <= 200); assert.ok(t.endsWith('\nSource: Example Travel'));
});

test('the line under the tool says what is left, in rupees when paid', () => {
  assert.equal(leftLine(S({ freeLeft: 1 })), '1 free left today'); assert.equal(leftLine(S({ freeLeft: 3 })), '3 free left today');
  assert.equal(leftLine(S({ unlimited: true, freeLeft: null })), 'No daily limit on your plan');
  assert.equal(leftLine(S({ freeLeft: 0 })), "Today's free ones are used. More tomorrow.");
  assert.equal(leftLine(S({ freeLeft: 0, paid: true, nextPaise: 500, buyReady: true })), "Today's free ones are used. The next one costs ₹5.");
  assert.equal(leftLine(S({ freeLeft: 0, paid: true })), "Today's free ones are used. Buying more is coming later.");
  assert.equal(leftLine(S({ freeLeft: 0, credits: 2 })), '2 bought ones left'); assert.equal(canMake(S({ freeLeft: 0, credits: 1 })), true);
  assert.equal(canMake(S({ freeLeft: 0, paid: true, nextPaise: 500 })), false); assert.equal(canMake(S({ on: false })), false); assert.equal(canMake(S({ unlimited: true, freeLeft: null })), true);
});

test('the screen takes no picture from the link and the tools sit behind their switches', () => {
  const scr = readFileSync(new URL('../src/screens/MakerLink.tsx', import.meta.url), 'utf8');
  assert.doesNotMatch(scr, /read\.image|<Image|Media /);
  const hub = readFileSync(new URL('../src/screens/StudioHub.tsx', import.meta.url), 'utf8');
  assert.match(hub, /useFeature\('makerFromLink'\)/); assert.match(hub, /route: fromLink && \(designOn \|\| storyOn\) \? 'MakerLink' : undefined/);
  const sw = readFileSync(new URL('../src/lib/sectionSwitches.ts', import.meta.url), 'utf8'); assert.match(sw, /MakerLink: 'makerFromLink'/);
});
