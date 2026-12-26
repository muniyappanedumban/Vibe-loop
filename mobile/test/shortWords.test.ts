import { readFileSync } from 'node:fs'; import { words } from '../src/chat/catchUpRules';
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { shortWords } from '../src/chat/shortWords'; import { customToken } from '../src/lib/stickerRules';
test('codes and secrets never show in one-line views; ordinary text is untouched', () => {
  for (const [t, w] of [['[[b:7]]', 'Sticker'], [customToken({ shape: 0, paint: 3, words: 'வணக்கம் 5%]' }), 'Sticker'], ['[[mystery:my secret]]', 'Special card'], ['[[place:11.0,77.0|Home]]', 'Special card'], ['[[mystery:' + 'a long secret '.repeat(13), 'Special card'], ['[[mystery:a ]] b and the cut en', 'Special card'], ['see [[b:7]]', 'see [[b:7]]'], ['hi', 'hi']]) assert.equal(shortWords(t), w);
});
test('no screen prints a message\'s raw text in a one-line view', () => {
  const src = ['screens/Chats.tsx', 'screens/HushSettings.tsx'].map(f => readFileSync(new URL(`../src/chat/${f}`, import.meta.url), 'utf8')).join('\n');
  for (const bad of ['{msg.replyTo.text}', 'title={m.plain ?? m.text}', 'remindFor.text}”', '${m.text.slice', 'sub={c.last?.text']) assert.ok(!src.includes(bad), bad);
  assert.equal(words({ id: '1', from: 'a', kind: 'text', text: '[[mystery:can you keep a secret]]', at: 1 }, 2), null);
});

test('a passed beat and a line to sing are plain words too, also cut short', () => { for (const t of ['[[relay:100|80000000|1]]', '[[line:' + 'c'.repeat(48) + ']]', '[[line:cccc']) assert.equal(shortWords(t), 'Special card'); assert.equal(shortWords('line: hello'), 'line: hello'); });
