// Owner 19 Dec: ads never interfere with private conversations; private chats are never used for targeting; a paid card always says
// "Sponsored" and RAJI's own suggestions are never paid. Reads the files as text, so it needs no server.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const read = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
test('no ad place is a chat, a call, Vault, payments, SOS, security, support or RAJI', () => {
  const s = read('../../backend/app/ads_auction.py'); const m = s.match(/HUSH_PLACEMENTS = \(([^)]*)\)/)!; const p = s.match(/PLACEMENTS = \(([^)]*)\) \+ HUSH_PLACEMENTS/)!;
  const all = [...m[1].matchAll(/"([a-z_]+)"/g), ...p[1].matchAll(/"([a-z_]+)"/g)].map(x => x[1]);
  assert.ok(all.length >= 9, String(all));
  for (const k of all) assert.doesNotMatch(k, /chat$|thread|call|vault|pay|sos|secur|support|raji|rji/, k);
  assert.match(s, /Never inside a chat, a call, Vault, payments, SOS,/);
});
test('the ad suggestions never read Hush messages', () => {
  const s = read('../../backend/app/ads_suggestions.py');
  assert.doesNotMatch(s, /models_chat|M\.Message\b|ChatMessage|from \.chat|hush_messages/);
});
test('every sponsored card says "Sponsored"; RAJI\'s own starting questions are never ads', () => {
  const sp = read('../src/components/Sponsored.tsx'); assert.match(sp, /Sponsored/);
  const r = read('../src/components/RajiHero.tsx'); assert.doesNotMatch(r, /Sponsored|\/ads\/|\/business\/campaigns|ad_seen|impression/i);
});
