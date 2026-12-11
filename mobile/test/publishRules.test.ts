// R187 section 18: the per-destination media rules, and their switch (OFF by default).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { publishProblem } from '../src/lib/publishRules.ts';

test('a Drop takes a carousel of photos or one video, never both', () => {
  assert.equal(publishProblem('post', { photos: 0, videos: 0 }), null);
  assert.equal(publishProblem('post', { photos: 3, videos: 0 }), null);
  assert.equal(publishProblem('post', { photos: 0, videos: 1 }), null);
  assert.match(publishProblem('post', { photos: 0, videos: 2 }) ?? '', /one video/);
  assert.match(publishProblem('post', { photos: 2, videos: 1 }) ?? '', /not both/);
  assert.match(publishProblem('post', { photos: 11, videos: 0 }) ?? '', /up to 10/);
});

test('a Blink takes one photo or one video; a thought takes no media', () => {
  assert.equal(publishProblem('story', { photos: 1, videos: 0 }), null);
  assert.equal(publishProblem('story', { photos: 0, videos: 1 }), null);
  assert.match(publishProblem('story', { photos: 2, videos: 0 }) ?? '', /one photo or one video/);
  assert.equal(publishProblem('thought', { photos: 0, videos: 0 }), null);
  assert.match(publishProblem('thought', { photos: 1, videos: 0 }) ?? '', /text only/);
});

test('the publish rules switch exists, is OFF by default, and the composer checks it', () => {
  const fc = readFileSync(new URL('../../backend/app/feature_center.py', import.meta.url), 'utf8');
  assert.match(fc, /setdefault\("publishRules", False\)/);
  const st = readFileSync(new URL('../src/screens/Studio.tsx', import.meta.url), 'utf8');
  assert.match(st, /useSwitch\('publishRules'\)/);
  assert.match(st, /publishProblem\(/);
});

test('a Flick takes one video and no photos (same rule as the server)', () => {
  assert.equal(publishProblem('flick', { photos: 0, videos: 1 }), null);
  assert.match(publishProblem('flick', { photos: 1, videos: 0 }) ?? '', /one video and no photos/);
  assert.match(publishProblem('flick', { photos: 1, videos: 1 }) ?? '', /one video and no photos/);
  assert.match(publishProblem('flick', { photos: 0, videos: 2 }) ?? '', /one video and no photos/);
});
