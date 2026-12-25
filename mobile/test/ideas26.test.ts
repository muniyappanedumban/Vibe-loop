// The 21 new features (owner 26 Dec): voice orders, picking by number, the printable book, medicine hours, and that every page has its switch.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync } from 'node:fs';
import { bookHtml, fits, orderOf, pickOf, planLine, saidNo, saidYes } from '../src/ideas/rules.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const read = (p: string) => __RFS(new URL(p, import.meta.url), 'utf8');
test('spoken orders in English and Indian languages', () => {
  assert.deepEqual(orderOf('Call Amma.'), { do: 'call', who: 'Amma' }); assert.deepEqual(orderOf('அம்மாவுக்கு போன் போடு'), { do: 'call', who: 'அம்மா' }); assert.deepEqual(orderOf('राहुल को कॉल करो'), { do: 'call', who: 'राहुल' });
  assert.deepEqual(orderOf('Message Arun that I am late'), { do: 'message', who: 'Arun', text: 'I am late' }); assert.deepEqual(orderOf('search idli recipe'), { do: 'search', text: 'idli recipe' }); assert.deepEqual(orderOf('post good morning Salem'), { do: 'post', text: 'good morning Salem' });
  assert.equal(orderOf('read').do, 'read'); assert.equal(orderOf('நிறுத்து').do, 'stop'); assert.equal(orderOf('the weather is nice').do, 'none'); assert.equal(orderOf('  ').do, 'none');
});
test('yes and no are whole answers, never a part of a sentence', () => { for (const y of ['Yes.', 'ஆமா', 'हाँ', 'సరే', 'ಹೌದು', 'ശരി']) assert.ok(saidYes(y), y); assert.ok(!saidYes('yes but later')); assert.ok(saidNo('வேண்டாம்')); assert.ok(!saidNo('no idea who that is')); });
test('say 1 or 2', () => { const n = ['அம்மா', 'பெரியம்மா']; assert.equal(pickOf('ஒன்று', n), 0); assert.equal(pickOf('two', n), 1); assert.equal(pickOf('3', n), -1); assert.equal(pickOf('பெரியம்மா', n), 1); assert.equal(pickOf('hello', n), -1); });
test('a spoken name finds friends, the exact one first', () => { const l = [{ name: 'Arun' }, { name: 'Arun Kumar' }, { name: 'Priya' }]; assert.deepEqual(fits('arun', l), [l[0]]); assert.deepEqual(fits('aru', l), [l[0], l[1]]); assert.deepEqual(fits('xyz', l), []); });
test('only a line that calls RAJI is a plan', () => { assert.ok(planLine('@RAJI plan Ooty on Saturday, 4 people')); assert.ok(!planLine('we should plan Ooty')); assert.ok(!planLine('@RAJI plan')); });
test('the book shows words as words', () => { const h = bookHtml('Paati <b>', [{ q: 'Q & A', text: '<script>x</script>', day: '1 Jan 2027' }]); assert.ok(!h.includes('<script>')); assert.ok(h.includes('&lt;script&gt;')); });
test('every page of the new features is behind its own switch', () => {
  const app = read('../App.tsx'); const pages = ['Town', 'Family', 'Post', 'GroupPlan', 'VoiceMode'].flatMap(f => [...read(`../src/ideas/${f}.tsx`).matchAll(/^export (?:function (\w+)\(|const (\w+) = withVault)/gm)].map(m => m[1] ?? m[2])); assert.equal(pages.length, 17);
  for (const p of pages) assert.match(app, new RegExp(`\\b${p}: needs\\('\\w+', ${p}\\)`), p);
});
test('RAJI is never called AI and no page asks the phone where it is', () => { for (const f of readdirSync(new URL('../src/ideas', import.meta.url))) { const s = read(`../src/ideas/${f}`); assert.doesNotMatch(s, /RAJI AI|expo-location|getCurrentPosition/, f); } });
test('the medicine reminder names no medicine', () => { const s = read('../src/lib/elderReminders.ts'); assert.match(s, /You asked for a reminder now/); assert.doesNotMatch(s, /\.name/); });
