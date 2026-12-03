// LOST work restored (vibeloop2 search-filters, mobile half): scam tips are explainable and local; link checks never send the link;
// each helper is actually used. (linkSafety/appLock import react-native, so they are checked by source here.)
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { scamTip } from '../src/chat/scamTips.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const read = (p: string) => __RFS(new URL('../' + p, import.meta.url), 'utf8');
test('scam tips: the warning signs, never a verdict', () => {
  assert.equal(scamTip('please share the OTP you got')?.id, 'otp');
  assert.equal(scamTip('enter your UPI PIN to receive ₹500')?.id, 'upi');
  assert.equal(scamTip('install AnyDesk so I can help')?.id, 'remote');
  assert.equal(scamTip('see you at 6'), null); assert.equal(scamTip(''), null);
  for (const t of ['share the OTP', 'UPI PIN to receive', 'AnyDesk', 'you have won a lottery', 'part-time job', 'KYC will expire today']) { const tip = scamTip(t)?.tip ?? ''; assert.ok(tip, t); assert.doesNotMatch(tip, /\b(is|are) (a )?scam(mer)?s?\b/i, t); }   // explains the sign, never names a person
});
test('link safety runs on the phone: only the staff blocklist is fetched, the link itself is never sent', () => {
  const s = read('src/lib/linkSafety.ts');
  assert.match(s, /call<\{ blockedDomains: string\[\] \}>\('GET', '\/safety\/link-blocklist'\)/);
  assert.equal((s.match(/call(<[^>]*>)?\(/g) ?? []).length, 1);
});
test('the restored pieces are wired in', () => {
  const chats = read('src/chat/screens/Chats.tsx');
  for (const k of ['scamTip(', 'quickReactions(recentR)', 'useComposerDraft(', 'useChatLists', "nav.navigate('ChatDecisions'"]) assert.ok(chats.includes(k), k);
  assert.match(read('App.tsx'), /ChatDecisions, DataUse/); assert.match(read('src/screens/Extras.tsx'), /<AppLockCard \/>/);
  assert.match(read('src/lib/outbox.ts'), /export const pause = /); assert.match(read('src/lib/outbox.ts'), /else if \(it\.status === 'queued'\) patch\(id, \{ status: 'paused'/); assert.match(read('src/lib/outbox.ts'), /pausing\.delete\(it\.id\);   \/\/ a pause that came during the last chunk/); assert.match(read('src/lib/uploads.ts'), /if \(paused\?\.\(\)\) throw new UploadPaused\(\)/);
});
