// The app ID is VibeLoop's for now (owner, 14 Dec: use the existing VibeLoop set-up), so the production build has its Firebase entry. The new link scheme works beside the old one, and a build never uses a wrong Firebase entry.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs'; import { spawnSync } from 'node:child_process';
import { parseIncoming } from '../src/lib/incoming'; import { pastedLink } from '../src/lib/pastedLink'; import { scanKind } from '../src/lib/scanKind'; import { safeApp } from '../src/learn/learnRouteModel';
const root = new URL('..', import.meta.url).pathname;
const google = JSON.parse(readFileSync(`${root}google-services.json`, 'utf8')).client.map((c: any) => c.client_info.android_client_info.package_name);
const build = (variant?: string) => { const env: any = { ...process.env, EXPO_PUBLIC_API_URL: 'https://api.example.in' }; delete env.APP_VARIANT; if (variant) env.APP_VARIANT = variant;
  const r = spawnSync(process.execPath, ['-e', "const c = require('./app.config.js')({ config: require('./app.json').expo }); console.log(JSON.stringify({ a: c.android.package, g: c.android.googleServicesFile, i: c.ios.bundleIdentifier, s: c.scheme }))"], { cwd: root, env, encoding: 'utf8' });
  return r.status === 0 ? JSON.parse(r.stdout) : { error: r.stderr }; };

test('each variant has its VibeLoop ID, and Firebase only when its file knows that ID', () => {
  for (const [v, a, i] of [['staging', 'app.vibeloop.mobile.staging', 'app.vibeloop.mobile'], ['ads', 'app.vibeloop.ads', 'app.vibeloop.ads'], [undefined, 'app.vibeloop.mobile', 'app.vibeloop.mobile']] as const) {
    const b = build(v); assert.equal(b.a, a); assert.equal(b.i, i); assert.deepEqual(b.s, ['loopvib', 'vibeloop']); assert.equal(b.g, google.includes(a) ? './google-services.json' : undefined); }
  const p = build('production'); assert.equal(p.a, 'app.vibeloop.mobile'); assert.equal(p.g, './google-services.json');
});
test('the native blur file takes the package of the build', async () => {
  const { createRequire } = await import('node:module'); const { inPackage } = createRequire(import.meta.url)('../plugins/withCallBlur.js')._test;
  const kt = readFileSync(`${root}plugins/callBlur/VlBlurProcessor.kt`, 'utf8');
  assert.match(inPackage(kt, 'app.loopvib.mobile.staging'), /^package app\.loopvib\.mobile\.staging\n/); assert.equal(inPackage(kt, 'app.loopvib.mobile'), kt);
});
test('loopvib:// and vibeloop:// links do the same', () => {
  const T = 'abcDEF123_-xyz4567890';
  for (const tail of [`qr/${T}`, 'open/PaymentResult?orderId=o1', 'open/Call']) assert.deepEqual(parseIncoming(`loopvib://${tail}`), parseIncoming(`vibeloop://${tail}`));
  assert.deepEqual(parseIncoming('loopvib://@riya'), { kind: 'resolve', url: 'loopvib://@riya' }); assert.equal(parseIncoming('loopvib://open/Call'), null); assert.equal(parseIncoming('xloopvib://p/1'), null);
  assert.equal(pastedLink(`Join: loopvib://open/CallLinkOpen?t=${T}`)?.route, 'CallLinkOpen'); assert.equal(pastedLink('loopvib://open/JoinCode?group=cv_1')?.route, 'JoinCode');
  assert.deepEqual(scanKind(`loopvib://qr/${T}`, false), { kind: 'join', token: T }); assert.equal(scanKind('loopvib://pair/otp_abc123.n0nce_ABCDEFG', false, true)?.kind, 'pair');
  assert.equal(safeApp('loopvib://open/Payout'), false);
});
