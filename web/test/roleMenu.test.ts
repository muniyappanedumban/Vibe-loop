import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mayOpen } from '../src/roleMenu.ts';

test('an older server sends no permissions: everything shows as before', () => { for (const p of ['/', '/billing', '/campaigns/new']) assert.equal(mayOpen(undefined, p), true); });
test('each role sees what the server lets it read', () => {
  const billing = ['billing.read', 'billing.write', 'campaigns.read', 'reports.read'];
  assert.equal(mayOpen(billing, '/billing'), true); assert.equal(mayOpen(billing, '/leads'), false); assert.equal(mayOpen(billing, '/campaigns/new'), false); assert.equal(mayOpen(billing, '/campaigns/cmp_1'), true);
  const leads = ['campaigns.read', 'leads.read'];
  assert.equal(mayOpen(leads, '/leads'), true); assert.equal(mayOpen(leads, '/invoices/x'), false); assert.equal(mayOpen(leads, '/analytics'), false);
});
test('help, team and settings are for everybody', () => { for (const p of ['/', '/support', '/team', '/settings', '/profile', '/learn']) assert.equal(mayOpen([], p), true, p); });
