import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { scamKind } from '../src/lib/scamCheck.ts';
test('the scams it is for', () => {
  assert.equal(scamKind('This is CBI. Your Aadhaar is used in a crime. Stay on the video call or you will be arrested.'), 'police');
  assert.equal(scamKind('You are under digital arrest'), 'police'); assert.equal(scamKind('आप डिजिटल अरेस्ट में हैं'), 'police');
  for (const t of ['Please send me the OTP you got', 'OTP batao jaldi', 'मुझे ओटीपी भेज दो']) assert.equal(scamKind(t), 'otp', t);
  assert.equal(scamKind('Your KYC is pending, account will be blocked'), 'kyc'); assert.equal(scamKind('Pay the processing fee to get the loan'), 'payment');
  assert.equal(scamKind('open http://12.3.4.5/x now'), 'link'); assert.equal(scamKind('install https://a.example/app.apk'), 'link');
});
test('ordinary talk and a real bank message are left alone', () => {
  for (const t of ['Dinner at 8?', 'The police station is near the bus stand', 'Never share your OTP with anyone', 'I got the OTP, signed in', 'https://www.example.in/news', 'Pay me back for lunch', 'My card is at home', 'hi', '', null]) assert.equal(scamKind(t as any), null, String(t));
});
test('the person\'s own switches and the admin\'s words', () => {
  assert.equal(scamKind('send me the otp', { otp: false }), null); assert.equal(scamKind('open http://12.3.4.5/x now', { links: false }), null);
  assert.equal(scamKind('Giraftari warrant hai', { words: ['giraftari warrant'] }), 'other');
});
test('the message never goes to the server', () => {
  const s = readFileSync(new URL('../src/components/ScamShield.tsx', import.meta.url), 'utf8');
  const sent = [...s.matchAll(/call(?:<[^(]*>)?\('(?:POST|PUT)'[^\n]*/g)].map(m => m[0]); assert.ok(sent.length >= 3);
  for (const l of sent) assert.doesNotMatch(l.split(').')[0], /text|plain|\bmsg/, l);
});
