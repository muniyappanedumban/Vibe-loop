import { test } from 'node:test';
import assert from 'node:assert/strict';
import { lookOver, openings, saysHello, type Line } from '../src/lib/openings.ts';

const L = (id: string, kind: Line['kind'], pattern = '{topic} ' + id): Line => ({ id, title: id, pattern, style: 'reveal', seconds: 3, ...(kind ? { kind } : {}) });
const ALL = [L('a', undefined), L('b', 'text'), L('s1', 'say'), L('s2', 'say'), L('p', 'picture'), L('n', 'sound')];

test('one idea, four openings, always in the same order', () => {
  const o = openings(ALL, 'pottery'); assert.deepEqual(o.map(x => x.kind), ['say', 'text', 'picture', 'sound']);
  assert.ok(o.every(x => x.words.startsWith('Pottery'))); assert.deepEqual(o, openings(ALL, 'pottery'));
  assert.deepEqual(openings(ALL, '  '), []); assert.deepEqual(openings([L('s1', 'say')], 'x').map(x => x.kind), ['say']);
});
test('"Another" moves one kind on and comes round again; a line without a kind is one for the video', () => {
  const at = (n: number) => openings(ALL, 'pottery', { say: n }).map(x => x.line.id);
  assert.notEqual(at(0)[0], at(1)[0]); assert.equal(at(0)[0], at(2)[0]); assert.deepEqual(at(0).slice(1), at(1).slice(1));
  assert.deepEqual(new Set([0, 1].map(n => openings(ALL, 'pottery', { text: n })[1].line.id)), new Set(['a', 'b']));
  assert.equal(openings(ALL, 'x')[2].more, 0);
});
test('a hello in many languages, and words that only begin like one', () => {
  for (const s of ['Hi guys, today', 'hello!', 'Welcome back to my page', 'வணக்கம், இன்று', 'नमस्ते दोस्तों', 'Vanakkam']) assert.equal(saysHello(s), true, s);
  for (const s of ['High in the hills', 'Guyside boat', 'Tea first', '', 'வணக்கத்துக்குரிய']) assert.equal(saysHello(s), false, s);
});
const cap = (text: string, at = 0, until?: number) => ({ text, align: 'center' as const, at, style: 'pop' as const, ...(until ? { until } : {}) });
const yes = (v: Parameters<typeof lookOver>[0]) => Object.fromEntries(lookOver(v).map(x => [x.id, x.ok]));
test('the look before posting reads the video itself', () => {
  assert.deepEqual(yes({ caption: '', captions: [], trimStart: 0 }), { words_there: false, no_hello: true, topic_first: false, cover: false, all_words: false });
  assert.deepEqual(yes({ caption: 'Filter coffee the slow way\n#coffee', captions: [cap('Not like this: coffee', 2.4, 5), cap('Hot water first', 6)], trimStart: 2, coverAt: 0 }), { words_there: true, words_short: true, no_hello: true, topic_first: true, cover: true, all_words: true });
  const long = yes({ caption: 'Hi friends welcome to my page', captions: [cap('Everything that you ever wanted to know about it')], trimStart: 0 }); assert.equal(long.words_short, false); assert.equal(long.no_hello, false);
  assert.equal(yes({ caption: '', captions: [cap('gone', 0, 2)], trimStart: 3 }).words_there, false);      // cut away with the start
});
