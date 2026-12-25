import { test } from 'node:test';
import assert from 'node:assert/strict';
import { closedNote } from '../src/closedNote.ts';
test('only the pages of a closed part say so', () => {
  assert.match(closedNote('adsdesk', '07 Ads Manager', ['ads']), /Ads are closed/); assert.match(closedNote('payouts', '11 Subscription and money', ['payments']), /Payments are closed/);
  assert.equal(closedNote('users', '09 Users and roles', ['ads', 'payments']), ''); assert.equal(closedNote('adsdesk', '07 Ads Manager', []), ''); assert.equal(closedNote('adsdesk', '07 Ads Manager', undefined), '');
});
test('promos are closed with the ads (first_release.py, NO_ADS), OneTap orders are not', async () => {
  const { sectionOf } = await import('../src/adminSections.ts');
  assert.match(closedNote('promos', sectionOf('promos'), ['ads', 'payments']), /Ads are closed/); assert.equal(closedNote('onetap', sectionOf('onetap'), ['ads']), '');
});
