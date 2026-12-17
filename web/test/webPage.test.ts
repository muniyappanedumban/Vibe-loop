import test from 'node:test';
import assert from 'node:assert/strict';
import { webProblem, webState, type WebPage } from '../src/bizToolsModel.ts';
const p: WebPage = { word: '', title: '', desc: '', about: '', image: null, imageText: '', contact: '', search: true, parts: [] };
test('website page: one thing to put right at a time', () => {
  assert.equal(webProblem(p), ''); assert.equal(webProblem({ ...p, word: 'kaapi-kadai' }), '');
  for (const word of ['ab', '-abc', 'abc-', 'a b c']) assert.match(webProblem({ ...p, word }), /address word/);
  assert.match(webProblem({ ...p, parts: [{ title: 'Offers', text: ' ' }] }), /Every part/); assert.match(webProblem({ ...p, image: '/media/x.jpg' }), /picture shows/);
});
test('website page: the state in plain words', () => { assert.equal(webState({ state: 'waiting', next: null }).word, 'Being checked'); assert.match(webState({ state: 'live', next: { at: 1 } }).word, /waits/); assert.equal(webState({ state: 'empty', next: null }).word, 'Not started'); });
