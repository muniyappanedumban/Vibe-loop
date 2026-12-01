// R44 #10 chatbot = existing Saathi (no second bot): OFF by default, existing /assistant API, consented handover, deletable, safe routes only.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { chatbotOn, followable } from '../src/lib/saathi.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const read = (p: string) => __RFS(new URL('../src/' + p, import.meta.url), 'utf8');
test('OFF unless exactly true', () => { assert.equal(chatbotOn({}), false); assert.equal(chatbotOn({ chatbot: 'on' }), false); assert.equal(chatbotOn({ chatbot: true }), true); });
test('a reply can only open screens the app allows', () => { assert.equal(followable({ route: 'SpeakUp' }), true); assert.equal(followable({ route: 'Payouts' }), false); });
test('uses the existing Saathi API, no second bot endpoint', () => {
  const s = read('screens/Saathi.tsx');
  for (const p of ["'/assistant/conversations'", '/assistant/conversations/${cid}/messages', '/assistant/conversations/${cid}/handover', "'DELETE', `/assistant/conversations/${cid}`"]) assert.ok(s.includes(p), p);
  assert.match(s, /consent: true/); assert.match(s, /Never share passwords, OTPs or card numbers/); assert.doesNotMatch(s, /\/bot\//);
  assert.match(read('screens/Hub.tsx'), /botOn \? <Btn[^\n]*navigate\('Saathi'/); assert.match(read('navigation/routes.ts'), /name: 'Saathi'/);
});
test('nothing stored before the first question; a failed send is marked; handover asks first', () => {
  const s = read('screens/Saathi.tsx');
  assert.doesNotMatch(s, /useEffect\(\(\) => \{[^\n]*POST', '\/assistant\/conversations'/); assert.match(s, /start\(\)\.then\(cid => call/);
  assert.match(s, /notSent: true/); assert.match(s, /sure \? handover\(\) : setSure\(true\)/);
});
