import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
test('team space: strictly OFF, only where the server knows it, and only admins get the switch', () => {
  const s = readFileSync('src/chat/screens/GroupInfo.tsx', 'utf8');
  assert.match(s, /teamSpaces === true/); assert.match(s, /\{teamOn && g\.onlyAdminsMedia !== undefined \? <CToggle(Row)? /); assert.match(s, /\{ onlyAdminsMedia: v \}/);
  assert.doesNotMatch(s, /allowDownload/, 'chat photos have no Save button, so that switch would do nothing');
});
