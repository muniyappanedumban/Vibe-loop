// 26 Dec (owner: "more smooth"): signing in never leaves a person stuck. A new code can be asked for, no internet keeps what was typed, and the reason stays on the page.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { refusedByServer } from '../src/lib/retryId.ts';
const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
const N = src('screens/NewSignIn.tsx'), K = src('screens/SkySignIn.tsx'), P = src('screens/PhoneFirst.tsx'), Q = src('components/QrSignIn.tsx'), S = src('screens/SignIn.tsx'), H = src('screens/Hub.tsx');

test('no internet, a server fault or "too many" is not a no: what was typed stays', () => {
  for (const s of [0, 408, 429, 500, 502, 504]) assert.equal(refusedByServer({ status: s }), false, String(s));
  for (const s of [400, 401, 403, 404]) assert.equal(refusedByServer({ status: s }), true, String(s));
  assert.match(N, /if \(refusedByServer\(e\)\) setCode\(''\)/); assert.match(P, /if \(refusedByServer\(e\)\) setCode\(''\)/);
});
test('the code step of the new sign-in can send a new code, in both looks, after the wait the server gives', () => {
  assert.match(N, /setWait\(t\?\.resendIn \?\? 30\)/); assert.match(N, /if \(e\?\.retryAfter\) setWait\(e\.retryAfter\)/); assert.match(N, /if \(busy \|\| wait > 0\) return;/);
  assert.match(N, /<Pressable onPress=\{send\} disabled=\{busy \|\| wait > 0\}/); assert.match(K, /p\.step === 'code' \? <Pressable onPress=\{p\.send\} disabled=\{p\.busy \|\| !!p\.wait\}/);
  assert.match(N, /React\.useEffect\(\(\) => \{ setWait\(0\); \}, \[ident\]\)/);      // another number does not wait for the first one
});
test('the reason stays on the page, and a wrong code does not wipe its own words', () => {
  assert.match(N, /const failed = \(e: any\) => \{ setNote\(e\.message\); show\(e\.message, 'err'\); \}/);
  assert.match(P, /if \(code \|\| emailCode\) setErr\(''\)/); assert.doesNotMatch(P, /setErr\(''\)[^\n]*\}, \[step[^\]]*code/);
  assert.equal(S.split('{whyLine}').length - 1, 4);      // the fourth: the two codes of a sign-up
});
test('a proof of the number that ran out has a way on, with the details kept', () => {
  assert.match(P, /mobile number again\/i/); assert.match(P, /setStep\('phone'\); \}\} accessibilityRole="button"/);
  assert.ok(readFileSync(new URL('../../backend/app/auth_otp.py', import.meta.url), 'utf8').includes('"Verify your mobile number again"'));      // the words the app looks for
});
test('waiting for another device goes on through a moment without internet, and "check your internet and try again" is not "expired"', () => {
  assert.match(Q, /if \(on && refusedByServer\(e\)\)/); assert.match(S, /catch \(e: any\) \{ if \(refusedByServer\(e\)\) \{ setApprove/);
  assert.ok(Q.indexOf('if (!refusedByServer(e)) setMsg(e.message)') > 0 && Q.indexOf('if (!refusedByServer(e)) setMsg(e.message)') < Q.indexOf('/not found|expired|again/i'));
});
test('Help that does not open still leads to a person; a settings search without a hit leads to Help', () => {
  const h = H.slice(H.indexOf('if (!home && down)'), H.indexOf('if (!home) return null')); assert.match(h, /LoadState err=/); assert.match(h, /navigate\('ContactSupport', \{ module \}\)/);
  assert.match(src('screens/SettingsFinder.tsx'), /hits\.length \? null : <Row icon="bulb"[^\n]*navigate\('ContentHub'\)/);
});
