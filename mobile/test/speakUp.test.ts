import test from 'node:test';
import assert from 'node:assert/strict';
import { speakUp } from '../src/lib/speakUp.ts';
const B = { category: 'scam', details: 'a long enough text' };
const server = (how: ('ok' | 'lost' | 'no')[]) => { const ids: string[] = []; return { ids, call: async (_m: string, _p: string, b: any) => { ids.push(b.id); const h = how.shift(); if (h === 'lost') throw new Error('timeout'); if (h === 'no') throw Object.assign(new Error('x'), { status: 409 }); return { ticket: 'SU-1' }; } }; };
test('the id has the form the server takes', async () => { for (let i = 0; i < 200; i++) { const s = server(['ok']); await speakUp(s.call, 'a', B); assert.match(s.ids[0], /^su_[a-z0-9]{12,32}$/); } });
test('a lost answer: the same report keeps its id, another text or account gets its own', async () => {
  const s = server(['lost', 'lost', 'lost', 'ok', 'ok']); for (const [w, b] of [['a', B], ['a', { ...B, details: 'another text here' }], ['b', B]] as const) await assert.rejects(speakUp(s.call, w, b));
  await speakUp(s.call, 'a', B); assert.equal(s.ids[3], s.ids[0]); assert.equal(new Set(s.ids.slice(0, 3)).size, 3); await speakUp(s.call, 'a', B); assert.notEqual(s.ids[4], s.ids[0]);
});
test('refused: the next try is a new report', async () => { const s = server(['no', 'ok']); await assert.rejects(speakUp(s.call, 'a', B)); await speakUp(s.call, 'a', B); assert.notEqual(s.ids[0], s.ids[1]); });
test('two taps send once', async () => { const s = server(['ok', 'ok']); await Promise.all([speakUp(s.call, 'a', B), speakUp(s.call, 'a', B)]); assert.equal(s.ids.length, 1); });
