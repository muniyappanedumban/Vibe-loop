import { test } from 'node:test';
import assert from 'node:assert/strict';
import { LOOKS } from '../src/lib/designKinds.ts';
import { asMessages, summaryCard, type CallSummary } from '../src/lib/callSummary.ts';
const W = { said: 'What was said', todo: 'To do', note: 'Made by RAJI' };
const S = (n: number, p: string): CallSummary => ({ id: 'x', convId: 'c', title: 'Trip plan', group: false, media: 'audio', at: Date.UTC(2026, 11, 15, 4), secs: 60, people: ['Riya', 'Aanya'], points: Array.from({ length: n }, (_, i) => `${i} ${p}`), todos: [{ who: 'Aanya', text: 'Send the tickets' }, { who: null, text: 'Bring water' }],
  ways: ['chat'], somebodySaidNo: false, keptUntil: 0, linkDays: 7, link: null });
test('messages hold every point and stay under the chat limit', () => {
  for (const [n, p] of [[0, ''], [3, 'short'], [30, 'a long point about the train and the room '.repeat(9).trim()]] as const) {
    const m = asMessages(S(n, p), W); assert.ok(m.every(x => x.length <= 3900 && x)); const all = m.join('\n');
    for (let i = 0; i < n; i++) assert.ok(all.includes(`• ${i} ${p}`)); assert.ok(all.includes('• Aanya: Send the tickets') && all.includes('• Bring water')); assert.equal(all.includes(W.said), n > 0);
  }
});
test('the picture shows all of it', () => {
  for (const [n, p] of [[1, 'One.'], [30, 'சனிக்கிழமை காலை ரயில் நிலையம் '.repeat(8).trim()]] as const) { const { ops, h } = summaryCard(S(n, p), W, LOOKS[0]); const t = ops.filter(o => o.t === 'text') as any[];
    assert.ok(t.every(o => o.y > 0 && o.y < h && !o.text.endsWith('…'))); assert.ok(t.some(o => o.text.startsWith(`${n - 1} `)) && t.some(o => o.text.includes('Send the tickets'))); }
});
