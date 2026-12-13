import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = readFileSync(new URL('../src/ads/leadChat.tsx', import.meta.url), 'utf8');
const screens = readFileSync(new URL('../src/ads/readScreens.tsx', import.meta.url), 'utf8');
test('lead chat button is behind features.leadChat and opens the Hush room', () => {
  assert.match(src, /leadChat === true/);
  assert.match(src, /if \(!on\) return null/);
  assert.match(src, /\/business\/leads\/\$\{encodeURIComponent\(lid\)\}\/chat/);
  assert.match(src, /screen: 'ChatRoom', params: \{ id: r\.convId \}/);
  assert.match(screens, /<LeadChatBtn lid=\{l\.id\} \/>/);
});
test('auto group per form: same route as the web, hidden while leadChat is off, shown on the Leads screen', () => {
  assert.match(src, /\/lead-forms\/\$\{encodeURIComponent\(fid\)\}\/auto-group/);
  assert.match(src, /if \(!on \|\| !forms\?\.length\) return null/);
  assert.match(screens, /<FormGroups \/>/);
});
