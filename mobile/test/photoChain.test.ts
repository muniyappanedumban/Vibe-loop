import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
// L1270: the photo-chain entry exists only behind features.photoReplyChain and uses the server's two routes.
test('photo chain app entry is switch-gated and calls the chain routes', () => {
  const s = readFileSync(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8');
  assert.match(s, /features as any\)\?\.photoReplyChain === true/);
  assert.match(s, /\{chainOn \? <CChip icon="camera"/);
  assert.match(s, /call\('POST', `\/conv\/\$\{id\}\/photo-chain`/);
  assert.match(s, /call<any\[\]>\('GET', `\/conv\/\$\{convId\}\/photo-chain\/\$\{msgId\}`\)/);
  assert.match(s, /chainOn && m\.ref\?\.type === 'photoChain' \? <ChainBar/);
});
