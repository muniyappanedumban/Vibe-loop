// R187: the hashtag page (features.topicPages, OFF) lists GET /topics/{tag} by the server's cursor; a post opens PostDetail.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const s = readFileSync(new URL('../src/screens/TopicPage.tsx', import.meta.url), 'utf8');
const addons = readFileSync(new URL('../src/screens/extras/index.ts', import.meta.url), 'utf8');
test('shown only with topicPages exactly true', () => { assert.match(s, /topicPages === true/); assert.match(s, /if \(!on\) return/); });
test('asks the topic with the encoded tag and the server cursor', () => { assert.match(s, /\/topics\/\$\{encodeURIComponent\(asked\)\}/); assert.match(s, /cursor=\$\{encodeURIComponent\(cursor\)\}/); });
test('a later page never repeats a post already shown', () => { assert.match(s, /!had\.has\(x\.id\)/); });
test('a post opens PostDetail with its id', () => { assert.match(s, /navigate\('PostDetail', \{ id: x\.id \}\)/); });
test('registered as a screen', () => { assert.match(addons, /Object\.assign\(ADDON_SCREENS, \{ TopicPage \}\)/); });
test('a late answer for an earlier tag is dropped, and a new tag always loads', () => {
  assert.match(s, /const asked = tag;/);
  assert.match(s, /if \(shown\.current !== asked\) return;/);
  assert.match(s, /useEffect\(\(\) => \{ shown\.current = tag; setItems\(\[\]\); setNext\(null\); setBusy\(false\); load\(null\);/);
  assert.match(s, /\(cursor && busy\)/);      // a busy earlier tag never blocks the first page of a new one
});
