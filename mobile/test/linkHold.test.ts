import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { linkHold, linkBlocked } from '../src/lib/linkHold.ts';
import { SENSITIVE, PAYING, callCounter } from '../src/lib/quietRules.ts';
import { startScreen } from '../src/lib/webTarget.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const rd = (f: string) => __RFS(new URL('../' + f, import.meta.url), 'utf8');
const pay = (id = 'o1') => ({ kind: 'open', target: { route: 'PaymentResult', params: { orderId: id } } }) as any; const qr = { kind: 'open', target: { route: 'QrJoin', params: { token: 'abcdefghij' } } } as any; const post = { kind: 'resolve', url: 'https://s.example/p/1' } as any;
function rig(st: any = {}) { const r: any = { t: 0, s: { online: true, route: 'Home', call: false, ...st }, opened: [] as any[] }; r.h = linkHold({ now: () => r.t, ttl: 1000, state: () => r.s, open: p => r.opened.push(p) }); return r; }

test('a waiting payment return cannot let another link through (363e8c0f opened the QR link over the shop)', () => {
  const r = rig({ route: 'Call' }); assert.equal(r.h.offer(pay()), 'held'); r.s.route = 'Stash'; assert.equal(r.h.offer(qr), 'dropped'); r.h.check(); assert.deepEqual(r.opened, [pay()]);
  const x = rig({ route: 'Call' }); x.h.offer(qr); x.s.route = 'Stash'; assert.equal(x.h.check(), true); assert.deepEqual(x.opened, []);
});
test('only another payment return replaces a waiting payment return', () => {
  const r = rig({ online: false }); r.h.offer(qr); assert.equal(r.h.offer(pay('a')), 'held'); for (const p of [qr, post]) assert.equal(r.h.offer(p), 'dropped'); assert.equal(r.h.offer(pay('b')), 'held');
  r.s.online = true; assert.equal(r.h.check(), false); assert.deepEqual(r.opened, [pay('b')]); r.h.check(); assert.equal(r.opened.length, 1);
});
test('an expired link never opens and no longer blocks others', () => {
  const r = rig({ online: false }); r.h.offer(pay()); r.t = 1000; assert.equal(r.h.offer(qr), 'held'); r.s.online = true; r.h.check(); assert.deepEqual(r.opened, [qr]);
  const x = rig({ online: false }); x.h.offer(post); x.t = 1000; x.s.online = true; assert.equal(x.h.check(), false); assert.deepEqual(x.opened, []);
});
test('what a link may cover', () => {
  const b = (p: any, route: string | null, call = false, online = true) => linkBlocked(p, { online, route, call });
  for (const r of SENSITIVE) assert.equal(b(qr, r), true, r);
  for (const r of PAYING) assert.equal(b(pay(), r), false, r);
  for (const r of ['Call', 'SignIn', 'TwoFactor', 'Payout', 'HushVault', 'LiveCamera']) assert.equal(b(pay(), r), true, r);
  assert.equal(b(qr, 'Home'), false); assert.equal(b(qr, null), false); assert.equal(b(pay(), 'Home', false, false), true);
  for (const r of ['Home', 'ChatRoom', 'Stash']) for (const p of [pay(), qr, post]) assert.equal(b(p, r, true), true);   // a call under another screen
});
test('nothing opens under a full-screen layer, and it opens once the layer closes', () => {
  for (const p of [pay(), qr, post]) assert.equal(linkBlocked(p, { online: true, route: 'ChatRoom', call: false, covered: true }), true);
  const r = rig({ route: 'Stash', covered: true }); assert.equal(r.h.offer(pay()), 'held'); r.s.covered = false; r.h.check(); assert.deepEqual(r.opened, [pay()]);
  assert.match(rd('src/lib/links.ts'), /covered: isCovered\(\)/); assert.match(rd('src/lib/guard.ts'), /calls\.active\(\) \|\| covers\.active\(\)/);
});
test('calls are counted: ending one twice, or one of two, is safe', () => {
  const c = callCounter(); assert.equal(c.active(), false); const a = c.hold(), b = c.hold(); a(); a(); assert.equal(c.active(), true); b(); assert.equal(c.active(), false);
});
test('every protected name is a real screen', () => {
  const app = rd('App.tsx'), ex = rd('src/screens/extras/index.ts'); const stack = app.slice(app.indexOf('const STACK'), app.indexOf('function GateOverlay'));
  const names = new Set([...(stack + ex + [...app.matchAll(/Stack\.Screen name="(\w+)"/g)].map(m => m[1]).join(' ')).matchAll(/[A-Za-z0-9]+/g)].map(m => m[0]));
  for (const n of [...SENSITIVE, ...PAYING]) assert.ok(names.has(n), `${n} is not a screen`);
  for (const n of PAYING) assert.ok(SENSITIVE.has(n), n);
  for (const n of ['BackstagePass', 'Props', 'PaymentResult', 'LiveCamera', 'ChangeEmail', 'HushVault']) assert.ok(SENSITIVE.has(n), n);
});
test('wiring: one list, calls really hold, links use the hold', () => {
  assert.match(rd('src/lib/guard.ts'), /from '\.\/quietRules'/); assert.equal(/new Set\(/.test(rd('src/lib/guard.ts') + rd('src/lib/links.ts')), false);
  for (const f of ['Parity', 'GroupCall']) assert.match(rd(`src/chat/screens/${f}.tsx`), /holdCall\(\)/, f);
  assert.match(rd('src/lib/links.ts'), /linkHold\(/); assert.equal(/setCallActive/.test(readdirSync(new URL('../src/lib', import.meta.url)).map(f => f.endsWith('.ts') ? rd('src/lib/' + f) : '').join('')), false);
});
test('signed out, a web address never shows the demo person', () => {
  for (const t of [null, 'Profile', 'Home', 'PostDetail', 'Settings', 'Today']) assert.equal(startScreen(t, 'none', 'Main'), 'Onboarding', String(t));
  assert.equal(startScreen(null, 'online', 'Main', true), 'SignIn'); assert.equal(startScreen('Profile', 'online', 'Main', true), 'SignIn'); assert.equal(startScreen(null, 'none', 'Main', true), 'Onboarding');      // 26 Dec: a browser tab opened again, without its key
  assert.equal(startScreen('SignIn', 'none', 'Main'), 'SignIn'); assert.equal(startScreen('Profile', 'online', 'ChatMain'), 'ChatMain'); assert.equal(startScreen(null, 'demo', 'Main'), 'Main'); assert.equal(startScreen('Onboarding', 'online', 'Main'), 'Onboarding');
});
