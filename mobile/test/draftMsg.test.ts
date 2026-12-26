import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { blankRow, draftRow, quoteOf, rowSig } from '../src/lib/draftMsg.ts';
const src = (p: string) => readFileSync(new URL('../src/' + p, import.meta.url), 'utf8');
/** What a drawn row reads without asking first (Bubble and the list in chat/screens/Chats.tsx). */
const reads = (m: any) => { rowSig(m, ''); m.reactions.reduce((n: number) => n + 1, 0); m.text.trim(); if (m.replyTo) m.replyTo.text.trim(); m.poll?.options.map((o: any) => o.votes); };

test('a text on its way draws before the server has answered: no reactions, no status', () => {
  const m = draftRow('c1', 'm1', { text: 'Hello' }, 5, []); reads(m);
  assert.deepEqual([m.id, m.convId, m.from, m.kind, m.text, m.at, m.pending, m.replyTo, m.status], ['m1', 'c1', 'me', 'text', 'Hello', 5, true, null, undefined]);
  assert.equal('effect' in m, false); assert.equal(draftRow('c1', 'm1', { text: 'x', effect: 'slam' }, 5, []).effect, 'slam');
});
test('a reply on its way quotes the words, never only an id', () => {
  const was = { ...blankRow('c1', 'a', 1), from: 'u2', text: 'Which day?' }, sealed = { ...blankRow('c1', 'b', 1), enc: {} as any, text: '', plain: 'Sealed words' };
  const m = draftRow('c1', 'm1', { text: 'Sunday', replyTo: 'a' }, 5, [was, sealed]); reads(m); assert.deepEqual(m.replyTo, { id: 'a', text: 'Which day?', from: 'u2' });
  assert.equal(quoteOf('b', [was, sealed])?.text, 'Sealed words'); assert.equal(quoteOf('b', [{ ...sealed, plain: undefined }])?.text, '');
  assert.equal(quoteOf('gone', [was]), null); assert.equal(quoteOf('a', [{ ...was, deleted: true }])?.text, ''); reads(draftRow('c1', 'm2', { text: 'x', replyTo: 'gone' }, 5, []));
});
test('a text that could not be sent still draws, and says why', () => { const m = { ...blankRow('c1', 'm1', 5), text: 'Hello', failed: 'No internet' }; reads(m); assert.match(rowSig(m, 'look'), /^look\|Hello\|.*No internet/); });
test('Hush and Glow draw one room, and both kinds of waiting message come from the typed rows', () => {
  const s = src('chat/useChat.ts'); assert.match(s, /draftRow\(convId, mid, b, Date\.now\(\)/); assert.match(s, /\.map\(i => \(\{ \.\.\.blankRow\(convId, i\.id, i\.at\)/); assert.doesNotMatch(s, /pending: true[^\n]*as any/);
  assert.doesNotMatch(src('lib/draftMsg.ts'), /as any|: any/);
});
