// R44 #1 subscriptions: what the app shows and offers for each server state (routes_subs.sub_json). Never "Renew" (payments closed, release 1).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { subView } from '../src/lib/subscription.ts';
const w = (t: number) => `d${t}`; const base = { planId: 'p1', planName: 'Fan', status: 'active', renewsAt: 100, cancelAtPeriodEnd: false };
test('active: cancel or change, renews date, pending plan named', () => {
  assert.deepEqual(subView(base, w), { title: 'Fan · active', line: 'Renews d100', actions: ['cancel', 'change'] });
  assert.match(subView({ ...base, pendingPlan: { id: 'p2', name: 'Super' } }, w)!.line, /changes to Super then/);
});
test('cancelled at period end: only resume, and says when it ends', () => assert.deepEqual(subView({ ...base, cancelAtPeriodEnd: true }, w), { title: 'Fan · ends d100', line: 'Cancelled: your perks stay until then. Resume to keep it.', actions: ['resume'] }));
test('past due: grace date, only cancel', () => { const v = subView({ ...base, status: 'past_due', graceUntil: 7 }, w)!; assert.deepEqual(v.actions, ['cancel']); assert.equal(v.endsNow, true); assert.equal(subView(base, w)!.endsNow, undefined); });
test('none or ended: nothing to manage', () => { assert.equal(subView(null, w), null); assert.equal(subView({ ...base, status: 'expired' }, w), null); });
test('the screen never offers a renewal payment', () => assert.doesNotMatch(fs.readFileSync(new URL('../src/screens/Money2.tsx', import.meta.url), 'utf8'), /subscription\/renew/));
test('cancel words follow the server: past due ends now; the pending plan is not offered again', () => { const m = fs.readFileSync(new URL('../src/screens/Money2.tsx', import.meta.url), 'utf8'); assert.match(m, /v\.endsNow \? 'Cancelled\. Your perks end now\.'/); assert.match(m, /p\.id !== sub\.pendingPlan\?\.id/); });
test('history: own list from /me/subscriptions/history, shown under the subscription card', () => { const m = fs.readFileSync(new URL('../src/screens/Money2.tsx', import.meta.url), 'utf8'); assert.match(m, /'GET', '\/me\/subscriptions\/history'/); assert.match(m, /<SubHistory \/>/); assert.doesNotMatch(m, /subscription\/renew/); });
