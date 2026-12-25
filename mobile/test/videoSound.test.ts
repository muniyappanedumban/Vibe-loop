import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
// 26 Dec 2026: with a Videos look on, the page passed sound={false}. Every video was silent for good and no button could change it.
const src = (f: string) => readFileSync(join(import.meta.dirname, '..', 'src', f), 'utf8');
const page = src('screens/Social.tsx'), clip = src('components/VideoClip.tsx');
test('the Videos page always follows the person’s own sound choice', () => { assert.doesNotMatch(page, /sound=\{!vlook\}/); assert.match(page, /sound ownSpeaker=\{!vlook\}/); });
test('every Videos look has a speaker button', () => { assert.match(page, /vlook && \(p as any\)\.mediaKind === 'video' \? <RailSpeaker/); assert.match(clip, /\(sound && ownSpeaker\) \|\| localSound/); });
