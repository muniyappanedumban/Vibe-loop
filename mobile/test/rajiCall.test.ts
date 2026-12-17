import test from 'node:test'; import assert from 'node:assert/strict';
import { view, addHeard, lineOf, callReads, listens, onlyCaptions } from '../src/lib/rajiCall';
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
  assert.match(fs.readFileSync('src/components/RajiCallLayer.tsx', 'utf8'), /const cap = useSwitch\('callCaptions'\), raji = a && b && c,[^\n]*\n  const shown = \(raji \|\| cap\) && live && !!callId;/);
  assert.match(fs.readFileSync('src/chat/screens/Parity.tsx', 'utf8'), /<RajiCallLayer [^\n]*muted=\{muted\}/, 'the layer knows when I am muted');
});
test('captions: a muted person is never turned into words, and only a phone that can is asked to listen', () => {
  const on = S({ on: true, parts: ['captions'] });
  assert.equal(listens(on, true, false), true); assert.equal(listens(on, true, true), false); assert.equal(listens(on, false, false), false); assert.equal(listens(S({}), true, false), false); assert.equal(listens(null, true, false), false);
  assert.equal(callReads('android', 33), true); assert.equal(callReads('android', 32), false); assert.equal(callReads('ios', '26.0'), false); assert.equal(callReads('web', 0), false);
  assert.equal(onlyCaptions(['captions']), true); assert.equal(onlyCaptions(['captions', 'summary']), false); assert.equal(onlyCaptions([]), false);
});
