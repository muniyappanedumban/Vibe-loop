// Audit O7, Tanglish typing help: rules + word list on the phone, suggestion only, OFF unless features.tanglishTyping === true.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { byRules, suggest, WORDS } from '../src/lib/tanglish';
import { apply } from '../src/lib/hinglish';

test('letter rules: long and short vowels, the dot on a bare consonant, joined letters', () => {
  for (const [a, b] of [['paal', 'பால்'], ['maram', 'மரம்'], ['kaalai', 'காலை'], ['pattu', 'பட்டு'], ['vandi', 'வண்டி'], ['sangu', 'சங்கு'], ['pazham', 'பழம்'], ['pachai', 'பச்சை'], ['meeting', 'மீடிங்'], ['train', 'ட்ரைன்'], ['thangkam', 'தங்கம்'], ['chinna', 'சின்ன'], ['vantha', 'வந்த'], ['kaatru', 'காற்று'], ['uppu', 'உப்பு']]) assert.equal(byRules(a), b, a);
});
test('the word list wins; only the last plain word is offered', () => {
  assert.equal(suggest('Vanakkam')!.to, 'வணக்கம்'); assert.equal(suggest('naal')!.to, 'நாள்'); assert.deepEqual(suggest('naalaiku vaanga'), { from: 'vaanga', to: 'வாங்க' });
  assert.equal(suggest('at 5'), null); assert.equal(suggest('http://x.in/'), null); assert.equal(suggest('a'), null);
  assert.ok(suggest('constructor')!.to.length > 3);   // a word that is also a name inside JavaScript
  assert.equal(apply('seri vaanga', suggest('seri vaanga')!), 'seri வாங்க');
});
test('the list holds only Tamil letters, and a suggestion never holds a Roman letter', () => {
  for (const [k, v] of Object.entries(WORDS)) { assert.match(k, /^[a-z]+$/); assert.match(v, /^[஀-௿]+$/); }
  for (const w of ['hello', 'phone', 'office', 'quiz', 'box']) assert.match(byRules(w), /^[஀-௿]+$/);
});
test('chat: OFF unless the switch is exactly true', () => {
  assert.match(readFileSync(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8'), /features\.tanglishTyping === true/);
});
