import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { askRajiMay, askRajiVoice, clipName, fromLine, problem, recorderType, starters } from '../src/askRajiModel.ts';
const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
test('hidden unless RAJI and its help are switched on; voice needs its own switch', () => { for (const f of [null, {}, { rji: true }, { rjiSupport: true }, { rji: 'yes', rjiSupport: true }]) assert.equal(askRajiMay(f as any), false); const f = { rji: true, rjiSupport: true }; assert.equal(askRajiMay(f), true); assert.equal(askRajiVoice(f), false); assert.equal(askRajiVoice({ ...f, rjiVoice: true }), true); });
test('a question needs words; an answer names its help pages once, and nothing when there is none', () => { assert.ok(problem(' a ')); assert.ok(problem('x'.repeat(501))); assert.equal(problem('Where is my invoice?'), null);
  assert.equal(fromLine({ answer: 'x', sources: [{ title: 'Bills' }, { title: 'Bills' }] }), 'From the help pages: Bills'); assert.equal(fromLine({ answer: null, sources: [{ title: 'Bills' }] }), ''); });
test('recording: what the browser can do', () => { assert.equal(recorderType(undefined), null); assert.equal(recorderType({ isTypeSupported: t => t === 'audio/mp4' }), 'audio/mp4'); assert.equal(recorderType({}), ''); assert.equal(clipName('audio/mp4'), 'question.m4a'); });
test('the page only asks: it calls no other address, and the menu waits for the server', () => { const p = src('askRaji.tsx'); assert.deepEqual([...new Set(p.match(/\/rji\/[a-z/]+/g))].sort(), ['/rji/support/ask', '/rji/support/capabilities', '/rji/support/voice', '/rji/voice/capabilities']); assert.match(src('workspace.tsx'), /rajiHelp \? \[\['\/raji', 'Ask RAJI'\] as const\]/); });
test('the first questions are guides that are published now, so each has an answer', () => {
  const art = (t: string) => ({ slug: t, title: t });
  assert.deepEqual(starters(null), []);
  assert.deepEqual(starters({ categories: [{ id: 'other', name: 'x', articles: [art('No')] }, { id: 'ads-guide', name: 'g', articles: [art('C'), art('D')] }, { id: 'ads-learn', name: 'l', articles: [art('A'), art('B')] }] }), ['A', 'B', 'C']);
});
