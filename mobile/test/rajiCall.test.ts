import test from 'node:test'; import assert from 'node:assert/strict';
import { view, addHeard, lineOf } from '../src/lib/rajiCall';
const S = (o: any) => ({ callId: 'c', on: false, askedBy: null, yes: [], parts: [], sign: null, words: 0, ...o });
test('RAJI on a call: each person sees ask, waiting, the question or the sign', () => {
  assert.equal(view(null, 'a'), 'none'); assert.equal(view(S({}), 'a'), 'ask');
  assert.equal(view(S({ askedBy: 'a', yes: ['a'] }), 'a'), 'waiting'); assert.equal(view(S({ askedBy: 'a', yes: ['a'] }), 'b'), 'question');
  assert.equal(view(S({ on: true, askedBy: 'a', yes: ['a', 'b'] }), 'b'), 'on');
});
test('captions keep the last lines and prefer the translation', () => {
  let h: any[] = []; for (let i = 0; i < 6; i++) h = addHeard(h, { who: 'x', text: 't' + i });
  assert.deepEqual(h.map(x => x.text), ['t2', 't3', 't4', 't5']); assert.equal(lineOf({ who: 'x', text: 'namaste', translated: 'hello' }), 'hello');
});
test('the call screen carries the RAJI layer, and the layer is behind the three switches', async () => {
  const fs = await import('node:fs'); assert.match(fs.readFileSync('src/chat/screens/Parity.tsx', 'utf8'), /<RajiCallLayer callId=/);
  assert.match(fs.readFileSync('src/chat/screens/Parity.tsx', 'utf8'), /<RajiCallLayer [^\n]*top=\{\(nameEnd \|\| /, 'it sits under the name and the notes, not on the picture or on "You are sharing your screen"');
  assert.match(fs.readFileSync('src/components/RajiCallLayer.tsx', 'utf8'), /const shown = a && b && c && live && !!callId;/);
});
