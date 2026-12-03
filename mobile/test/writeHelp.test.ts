import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = (f: string) => readFileSync(`src/${f}`, 'utf8');

test('writing help is strictly OFF, and waits until the server has a text model', () => {
  const w = src('components/WriteHelp.tsx');
  assert.match(w, /features as any\)\.studioWrite === true\)/); assert.match(w, /return on && me \? <Open/); assert.match(w, /if \(!ready\) return null;/);
});
test('a post made from it says so, also after a draft, and only while some of that text is there', () => {
  const s = src('screens/Studio.tsx');
  assert.match(s, /if \(aiText && text\.trim\(\)\) body\.aiMade = true;/); assert.match(s, /aiText \? \{ ai: true \}/); assert.match(s, /setAiText\(b\.ai === true\)/); assert.match(s, /if \(!v\.trim\(\)\) setAiText\(false\)/);
  assert.match(src('screens/Create.tsx'), /navigate\('NewPost', \{ text, aiMade: true \}\)/);
});
test('AI text is added below what was typed, is marked in the outbox too, and stays out of Blinks', () => {
  const s = src('screens/Studio.tsx');
  assert.match(s, /setText\(x => \(x\.trim\(\) \? `\$\{x\.trimEnd\(\)\}\\n\\n\$\{v\}` : v\)/); assert.equal(s.split('aiMade: true').length - 1, 1); assert.match(s, /if \(mode === 'story' && aiText && text\.trim\(\)\) return show/);
  assert.match(src('screens/Social.tsx'), /p\.aiMade \? ` · \$\{\$t\("app\.screens\.Social\.ai_made", "Made with AI"\)\}`/);
});
