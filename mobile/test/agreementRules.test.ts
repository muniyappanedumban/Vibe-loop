import test from 'node:test';
import assert from 'node:assert/strict';
import { agreementDays, agreementNow, waitsForMe, type Agreement } from '../src/lib/agreementRules';

const a = (x: Partial<Agreement>): Agreement => ({ id: 'agr_1', kind: 'vendor', kindName: 'Seller', title: 'Selling', name: 'A store', party: 'store', version: 1, state: 'accepted', from: null, until: null, acceptedAt: 1, soon: false, at: 1, ...x });
test('an agreement says where it stands', () => {
  assert.deepEqual([a({ state: 'sent' }), a({}), a({ from: 200 }), a({ until: 300, soon: true }), a({ until: 100 }), a({ state: 'sent', until: 50 }), a({ state: 'refused' }), a({ state: 'replaced' }), a({ state: 'over' })].map(x => agreementNow(x, 100)), ['ask', 'yes', 'later', 'soon', 'over', 'over', 'no', 'newer', 'over']);
  assert.equal(waitsForMe(a({ state: 'sent' })), true); assert.equal(waitsForMe(a({})), false);
});
test('the last day is the day before the end', () => { assert.deepEqual(agreementDays(a({ from: 5, until: 100 })), { from: 5, last: 99 }); assert.equal(agreementDays(a({})).last, null); });
