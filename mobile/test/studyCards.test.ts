import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { HOURS, hourLabel } from '../src/lib/studyHours';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const rd = (f: string) => __RFS(new URL(`../src/${f}`, import.meta.url), 'utf8');
test('reminder hours: the saved one stays in the list, read the Indian way', () => { assert.deepEqual(HOURS(null), [7, 12, 17, 19, 21]); assert.deepEqual(HOURS(6), [6, 7, 12, 17, 19, 21]); assert.deepEqual(HOURS(7), HOURS(null)); assert.deepEqual([0, 7, 12, 21].map(hourLabel), ['12 AM', '7 AM', '12 PM', '9 PM']); });
test('study cards, post terms and creator notes stay hidden while their switch is off', () => {
  assert.match(rd('screens/Extras.tsx'), /flashcards === true \? <Row/); assert.match(rd('components/PostTerms.tsx'), /contentLicensing === true/); assert.match(rd('screens/CreatorLearn.tsx'), /creatorMemory === true/);
  assert.match(rd('screens/PostMedia.tsx'), /<PostTermsPick .*<TryOutCard/); assert.match(rd('screens/extras/index.ts'), /StudyCards, CreatorMemory/); });
