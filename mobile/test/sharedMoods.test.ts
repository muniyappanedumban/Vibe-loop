// L184: share a Mood to a chat (sharedMoods, OFF) and Mood insights (moodInsights, OFF), both asking the server.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (p: string) => __RFS(new URL(`../${p}`, import.meta.url), 'utf8');
const x = src('src/chat/MoodExtras.tsx');

test('the Share button is behind sharedMoods and goes through the existing ShareToChat with type mood', () => {
  assert.match(x, /useFeature\('sharedMoods'\)/);
  assert.match(x, /navigation\.navigate\('ShareToChat', \{ type: 'mood', id, title \}\)/);
  assert.match(src('src/chat/screens/Mood.tsx'), /\{!mine \? <MoodShareButton id=\{v\.id\}/);
});

test('insights are behind moodInsights and read the server (counts only)', () => {
  assert.match(x, /useFeature\('moodInsights'\)/);
  assert.match(x, /call<Insights>\('GET', '\/me\/moods\/insights'\)/);
  assert.match(src('src/chat/screens/Mood.tsx'), /<CHeader title=\{title\} \/><MoodInsightsCard \/>/);
});

test('a Mood card in a chat opens the Mood, and an ended one opens nothing', () => {
  const c = src('src/chat/screens/Chats.tsx');
  assert.match(c, /m\.ref\.type === 'mood' \? \(m\.ref\.gone \? undefined : navigation\.navigate\('StatusView', \{ id: m\.ref\.id \}\)\)/);
});
