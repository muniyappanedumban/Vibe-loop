// R49 timeline, subtitles and rule-based edit commands.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { hNew, add, move, resize, setHidden, setLocked, duplicate, remove, restore, undo, redo, onTrack, forRender, MIN_LEN } from '../src/lib/timeline.ts';
import { toSrt, toVtt, bilingual } from '../src/lib/subtitles.ts';
import { parse, apply } from '../src/lib/editCommands.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('elements: add, move (clamped), resize (min length), hide, lock, duplicate, soft delete + restore, undo/redo', () => {
  let h = hNew(20); h = add(h, { id: 'a', track: 'captions', start: 2, end: 5, label: 'Hook' });
  h = move(h, 'a', 100); assert.deepEqual([h.now.els[0].start, h.now.els[0].end], [17, 20]);
  h = resize(h, 'a', 'end', 0); assert.equal(+(h.now.els[0].end - h.now.els[0].start).toFixed(2), MIN_LEN);
  h = setHidden(h, 'a', true); assert.equal(forRender(h.now).length, 0); h = setHidden(h, 'a', false);
  h = setLocked(h, 'a', true); const locked = move(h, 'a', -5); assert.equal(locked, h); assert.equal(remove(h, 'a'), h); h = setLocked(h, 'a', false);
  h = duplicate(h, 'a'); assert.equal(onTrack(h.now, 'captions').length, 2);
  h = remove(h, 'a'); assert.equal(onTrack(h.now, 'captions').length, 1); h = restore(h, 'a'); assert.equal(onTrack(h.now, 'captions').length, 2);
  const before = h.now; h = undo(h); assert.notEqual(h.now, before); h = redo(h); assert.equal(h.now, before);
});
test('SRT and VTT', () => {
  const cues = [{ start: 61.5, end: 63, text: 'நம்ம ஊரு' }, { start: 0, end: 1.25, text: 'Hello --> world' }, { start: 5, end: 4, text: 'bad' }];
  assert.equal(toSrt(cues), '1\n00:00:00,000 --> 00:00:01,250\nHello → world\n\n2\n00:01:01,500 --> 00:01:03,000\nநம்ம ஊரு\n');
  assert.ok(toVtt(cues).startsWith('WEBVTT\n\n00:00:00.000 --> 00:00:01.250'));
  assert.equal(bilingual([{ start: 0, end: 2, text: 'Namma Ooru' }], [{ start: 0.5, end: 1.5, text: 'Our town' }])[0].text, 'Namma Ooru\nOur town');
});
test('commands are rules, not guesses; only the asked thing changes; undo works', () => {
  assert.equal(parse('make captions bigger').kind, 'captionSize'); assert.equal(parse('Make a 30 second version').kind, 'trimTo'); assert.equal(parse('remove music').kind, 'removeTrack');
  assert.deepEqual(parse('add title: Namma Ooru'), { kind: 'addTitle', text: 'Namma Ooru' }); assert.equal(parse('make it more cinematic please').kind, 'unknown');
  let h = hNew(60); h = add(h, { id: 'c', track: 'captions', start: 0, end: 5, label: 'x', data: { size: 28 } }); h = add(h, { id: 'm', track: 'music', start: 0, end: 60, label: 'bg' }); h = add(h, { id: 'v', track: 'video', start: 40, end: 50, label: 'clip' });
  const r1 = apply(h, parse('bigger captions')); assert.equal(r1.h.now.els.find(e => e.id === 'c')!.data!.size, 34); assert.equal(r1.h.now.els.find(e => e.id === 'm'), h.now.els.find(e => e.id === 'm'));
  const r2 = apply(h, parse('make a 30 second version')); assert.equal(r2.h.now.duration, 30); assert.equal(r2.h.now.els.find(e => e.id === 'v')!.deleted, true); assert.equal(r2.h.now.els.find(e => e.id === 'm')!.end, 30);
  assert.equal(apply(h, parse('what is this')).h, h);
});
test('the timeline screen is OFF unless videoTimeline is exactly true, and Hush stays private', async () => {
  const fs = await import('node:fs'); const s = __RFS(new URL('../src/screens/VideoTimeline.tsx', import.meta.url), 'utf8');
  assert.match(s, /features\.videoTimeline === true/); assert.match(s, /Hush: private, your own media only/); assert.doesNotMatch(s, /'POST'|\bcall\(/);   // the screen sends nothing to the server
});
