import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { allowedWebTarget, allowedWebTab, webParams, WEB_TABS } from '../src/lib/webTarget.ts';
import { OUTSIDE, parseIncoming } from '../src/lib/incoming.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const app = __RFS(new URL('../App.tsx', import.meta.url), 'utf8'); const qs = (s: string) => { const q = new URLSearchParams(s); return (k: string) => q.get(k); };

test('screens that act, take money, or load a url, person or object never open from a web address', () => {
  for (const r of ['Call', 'GroupCall', 'SnapView', 'LiveCamera', 'Live', 'WatchParty', 'ShareToChat', 'ChatRoom', 'NewPost', 'StatusCompose', 'Payout', 'PayoutDetails', 'Props', 'Stash', 'BackstagePass', 'BoostCreate',
    'BusinessBilling', 'DeleteAccount', 'Devices', 'TwoFactor', 'SecurityCenter', 'ChangeEmail', 'ChangeHandle', 'GuardianConsent', 'AccountRecovery', 'HushVault', 'Vault', 'Main', 'ChatMain',
    'constructor', '__proto__', 'toString', 'hasOwnProperty', '', ' Home', 'home', 'Home/x']) assert.equal(allowedWebTarget(r), null, r);
  assert.equal(allowedWebTarget(null), null);
});
test('both tab sets and the portal links still work', () => {
  assert.deepEqual([...WEB_TABS], 'Home Explore Create Motion Profile Chats Friends Vibes Towns ChatMe Today Spaces Me Inbox Rooms Work VaultTab HushMe'.split(' '));
  for (const t of [...WEB_TABS, 'Onboarding', 'SignIn', 'Channels', 'MyLibrary', 'PostDetail', 'Blog']) assert.equal(allowedWebTarget(t), t);
  assert.equal(allowedWebTab('Inbox'), 'Inbox'); for (const t of ['Call', 'PostDetail', 'constructor', null]) assert.equal(allowedWebTab(t), null);
});
test('only known params with a safe value reach a screen', () => {
  assert.deepEqual(webParams('PostDetail', qs('id=p1&product=x&url=https://evil.example&autostart=true')), { id: 'p1' });
  assert.deepEqual(webParams('ProductView', qs('id=prod_1&product=%7B%7D')), { id: 'prod_1' });
  for (const q of ['', 'id=', 'id=../x', 'id=a%2Fb', 'id=' + 'x'.repeat(65), 'id=a%0A', 'ID=p1']) assert.equal(webParams('PostDetail', qs(q)), null, q);
  assert.deepEqual(webParams('Blog', qs('module=hush')), { module: 'hush' }); assert.deepEqual(webParams('Blog', qs('module=evil&x=1')), {});
  assert.deepEqual(webParams('Settings', qs('section=account&url=x')), {});
});
test('one list: whatever an outside app link may open, a web address may too, with the same checks', () => {
  for (const r of Object.keys(OUTSIDE)) assert.equal(allowedWebTarget(r), r);
  assert.deepEqual(webParams('PaymentResult', qs('orderId=o1&status=paid')), (parseIncoming('vibeloop://open/PaymentResult?orderId=o1&status=paid') as any).target.params);
  assert.equal(webParams('PaymentResult', qs('orderId=a/b')), null); assert.equal(webParams('QrJoin', qs('token=short')), null);
});
test('App uses the list everywhere it reads ?s= and no screen reads autostart', () => {   // fails on the code before this change
  assert.equal(/navigate\(target, params\)/.test(app.replace(/\s+/g, ' ')) && !/webParams\(/.test(app), false);
  for (const m of app.matchAll(/get\('s'\)/g)) assert.match(app.slice(Math.max(0, m.index! - 40), m.index!), /allowedWebTarget\(/);
  assert.equal(/q\?\.forEach/.test(app), false); assert.equal(/[A-Z_]+_TABS\[target\]/.test(app), false);
  for (const f of ['../src/chat/screens/Parity.tsx', '../src/navigation/routes.ts']) assert.equal(__RFS(new URL(f, import.meta.url), 'utf8').includes('autostart'), false, f);
});
test('R44 games and Saathi open by address (no params; each has its own OFF switch); a call or payout never does', async () => {
  const { allowedWebTarget } = await import('../src/lib/webTarget.ts');
  for (const n of ['GameConsole', 'GameGrid', 'GameGuess', 'GameMemory', 'GameQuiz', 'Saathi']) assert.equal(allowedWebTarget(n), n);
  for (const n of ['Call', 'GroupCall', 'Payouts', 'TwoFactor']) assert.equal(allowedWebTarget(n), null);
});
