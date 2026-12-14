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
test('R49: the document goes to the server and comes back the same; a shorter version is a cut; a track locked elsewhere is untouched', async () => {
  const { fromServer, toServer, addSuggested, setCut } = await import('../src/lib/timeline.ts');
  let h = hNew(60); h = add(h, { id: 'c', track: 'captions', start: 1, end: 3, label: 'வணக்கம்' }); h = add(h, { id: 'a', track: 'animation', start: 0, end: 2, label: 'Zoom' }); h = add(h, { id: 'm', track: 'motion', start: 0, end: 2, label: 'T' });
  h = { ...h, now: { ...h.now, posted: true } }; const steps = h.past.length; h = apply(h, parse('make a 30 second version')).h; assert.equal(h.past.length, steps + 1);
  const s = toServer(h.now); assert.deepEqual(s.map(t => t.kind).sort(), ['captions', 'gfx', 'video']);
  assert.equal(s.find(t => t.kind === 'captions')!.items[0].text, 'வணக்கம்'); assert.deepEqual(s.find(t => t.kind === 'video')!.items.map(i => [i.at, i.until, i.cut]), [[30, 60, true]]);
  const back = fromServer(s, 60); assert.equal(back.duration, 60); assert.deepEqual(back.els.map(e => [e.id, e.track]).sort(), [['a', 'animation'], ['c', 'captions'], ['end-cut', 'video'], ['m', 'motion']]); assert.deepEqual(toServer(back), s);
  const again = apply({ past: [], now: back, future: [] }, parse('make a 60 second version')); assert.equal(again.h.now.els.some(e => e.id === 'end-cut'), false);   // longer again after reopening
  const shut = { ...h, now: { ...h.now, els: h.now.els.map(e => (e.id === 'end-cut' ? { ...e, locked: true } : e)) } };
  for (const s of ['make a 20 second version', 'make a 60 second version']) { const r = apply(shut, parse(s)); assert.equal(r.h, shut); assert.match(r.said, /locked/); }   // a locked end stays
  const local = apply(hNew(60), parse('make a 30 second version')).h; assert.equal(undo(local).now.duration, 60);
  const fixed = { id: 'music', kind: 'music', locked: true, items: [{ id: 'x', at: 0, until: 5, src: '/media/a.mp3' }] };
  const d = fromServer([fixed], 60); assert.equal(d.els[0].locked, true); assert.deepEqual(toServer(d, [fixed]), [fixed]);
  const p = addSuggested(hNew(20), [{ at: 2, until: 4 }, { at: 0, until: 0.2 }], []); assert.equal(p.n, 1); assert.deepEqual([p.h.now.els[0].start, p.h.now.els[0].end], [2.12, 3.88]); assert.equal(undo(p.h).now.els.length, 0);
  assert.equal(addSuggested(p.h, [{ at: 2, until: 4 }]).n, 0);   // asked twice: not added twice
  const k = setCut(setCut(p.h, p.h.now.els[0].id, false), p.h.now.els[0].id, true); assert.deepEqual(k.now.els[0].data, { cut: true });
  assert.equal(addSuggested(hNew(20), [], [5, 9]).n, 3);
});
test('R49: typed edits in Indian languages and mixed', () => {
  for (const t of ['music remove pannu', 'gaana hatao', 'இசையை நீக்கு', 'இசை நீக்கு', 'संगीत हटाओ', 'సంగీతం తీసేయి', 'ಸಂಗೀತ ತೆಗೆ', 'സംഗീതം ഒഴിവാക്കുക', 'গান সরাও', 'paattu remove pannunga', 'સંગીત હટાવો', 'ਸੰਗੀਤ ਹਟਾਓ']) assert.deepEqual(parse(t), { kind: 'removeTrack', track: 'music' }, t);
  for (const t of ['caption bada karo', 'caption perusu pannu', 'कैप्शन बड़ा करो', 'கேப்ஷன் பெரிதாக்கு', 'క్యాప్షన్ పెద్దగా చేయి']) assert.deepEqual(parse(t), { kind: 'captionSize', size: 'bigger' }, t);
  assert.deepEqual(parse('caption chota karo'), { kind: 'captionSize', size: 'smaller' });
  for (const t of ['30 second ka video banao', '30 வினாடி வீடியோ', '३० सेकंड वीडियो बनाओ', '30 seconds aakku']) assert.deepEqual(parse(t), { kind: 'trimTo', seconds: 30 }, t);
  for (const t of ['remove pauses', 'cut the silence', 'khamoshi hatao', 'மௌனம் நீக்கு']) assert.deepEqual(parse(t), { kind: 'pauses' }, t);
  assert.deepEqual(parse('cut 3 to 5 seconds'), { kind: 'cutPart', from: 3, to: 5 }); assert.deepEqual(parse('3 se 5 second hatao'), { kind: 'cutPart', from: 3, to: 5 });
  for (const t of ['nice music', 'video accha hai', 'பாட்டு நல்லா இருக்கு', '30', 'hatao']) assert.equal(parse(t).kind, 'unknown', t);
  const r = apply(hNew(20), parse('cut 3 to 5 seconds')); assert.deepEqual(r.h.now.els.map(e => [e.start, e.end, e.data?.cut]), [[3, 5, true]]);
});
test('R49: only a posted Glow Drop is kept on the server', () => {
  const s = __RFS(new URL('../src/screens/VideoTimeline.tsx', import.meta.url), 'utf8');
  assert.match(s, /const id = mode === 'glow' && route\?\.params\?\.id/); assert.match(s, /\{id \? <TimelineSync id=\{id\}/);
});
test('a posted video shows the rows that reach the video, and a chosen sound goes to the server with its file', async () => {
  const L = await import('../src/lib/timeline.ts'); const d = L.fromServer([], 11); assert.deepEqual(L.rowsFor(d), ['video', 'captions', 'music', 'sfx']);
  assert.ok(L.rowsFor(L.fromServer([{ id: 'v', kind: 'voice', items: [{ id: 'x', at: 0, until: 2 }] }], 11)).includes('voice'));   // what is there already is never hidden
  let h = L.hNew(11, [{ id: 'm', track: 'music', start: 2, end: 5, label: 'Music' }]); h = L.withSound(h, 'm', { url: '/media/a.m4a', name: 'Rain', durationSec: 30 });
  const i = L.toServer(h.now)[0].items[0] as any; assert.equal(i.src, '/media/a.m4a'); assert.equal(i.label, 'Rain'); assert.equal(i.at, 2); assert.equal(i.until, 11);
});
