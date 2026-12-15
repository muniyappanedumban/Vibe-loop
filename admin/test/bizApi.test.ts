import { test } from 'node:test';
import assert from 'node:assert/strict';
import { price, settingsProblem } from '../src/bizApi.ts';

const ok = { perKeyDay: '2000', perMinute: '60', keysPerOrg: '10', msgPaise: '', monthPaise: '' };
test('limits must be whole numbers in range; an empty price means not set', () => {
  assert.equal(settingsProblem(ok), null);
  assert.match(settingsProblem({ ...ok, perKeyDay: '0' })!, /per key per day/);
  assert.match(settingsProblem({ ...ok, perMinute: '1.5' })!, /per minute/);
  assert.match(settingsProblem({ ...ok, keysPerOrg: '99' })!, /Keys per business/);
  assert.match(settingsProblem({ ...ok, msgPaise: '-3' })!, /per message/);
  assert.equal(settingsProblem({ ...ok, msgPaise: '25', monthPaise: '49900' }), null);
});
test('a price is shown in rupees, or as not set', () => {
  assert.equal(price(null), 'not set'); assert.equal(price(49900), '₹499'); assert.equal(price(25), '₹0.25');
});
