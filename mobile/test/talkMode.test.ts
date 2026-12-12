// L1621: the conversation style picker (features.regionalTalkModes, OFF) offers exactly the server's list and saves to settings.talkMode.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const me = readFileSync(new URL('../src/chat/screens/Me.tsx', import.meta.url), 'utf8');
const reg = readFileSync(new URL('../../backend/app/settings_registry.py', import.meta.url), 'utf8');
test('the app offers the server\'s modes, no more and no fewer', () => {
  const server = JSON.parse(/"settings\.talkMode".*?allowed=(\[[^\]]+\])/.exec(reg)![1]);
  const app = [...me.matchAll(/\['(auto|english|hinglish|tanglish|script)', '/g)].map(m => m[1]);
  assert.deepEqual(app, server);
});
test('shown only behind the switch, saved through the one settings writer', () => {
  assert.match(me, /regionalTalkModes === true/); assert.match(me, /\{talkOn \? <CCard/); assert.match(me, /setSetting\('talkMode'/);
});
