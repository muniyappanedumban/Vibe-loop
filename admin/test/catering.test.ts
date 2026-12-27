// Catering & Events tab set: the pure words and sums (src/catering.ts). Server routes are vibeloop5's; here only what the admin page does with the answers.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fromHash, kindQs, kindWord, namesOf, linesOf, providerWord, slabsOf, slabLines, stateWord, stepsFor, sum, withStaffing, staffingRows, STEPS, TABS, LISTS, STATE_WORDS } from '../src/catering';

test('every booking state and every step has plain words; the steps a state allows make sense', () => {
  for (const s of ['asked', 'quoteNeed', 'quoteSent', 'approval', 'pay', 'paying', 'yes', 'prep', 'ready', 'going', 'came', 'cancelAsk', 'cancelled', 'refundDue', 'refunded', 'disputed', 'no', 'missed']) assert.ok(STATE_WORDS[s], s);
  assert.equal(stateWord('unknownX'), 'unknownX');
  for (const [k, l, why] of STEPS) assert.ok(k && l && why);
  assert.deepEqual(stepsFor('paying', true), ['outsideYes', 'outsideNo', 'cancel']);
  assert.deepEqual(stepsFor('paying', false), ['cancel']);
  assert.deepEqual(stepsFor('refundDue', false), ['refunded']);
  assert.deepEqual(stepsFor('disputed', false), ['refund', 'disputeClose', 'cancel']);
  assert.deepEqual(stepsFor('came', false), ['refund']);
  assert.deepEqual(stepsFor('cancelled', true), []);
  assert.equal(providerWord('sent', 'Send the GST paper'), 'Under review · more info asked'); assert.equal(providerWord('open'), 'Approved');
  assert.equal(kindWord('event_plan'), 'Event planner'); assert.equal(kindQs(''), ''); assert.equal(kindQs('catering'), '&kind=catering');
});

test('name lists keep known ids, drop repeats and empty lines; bands must touch and only the last may be open', () => {
  const was = [{ id: 'e1', name: 'Wedding' }, { id: 'e2', name: 'Birthday' }];
  assert.deepEqual(namesOf('Wedding\n\n birthday \nCorporate\nwedding', was), [{ id: 'e1', name: 'Wedding' }, { id: 'e2', name: 'Birthday' }, 'Corporate']);
  assert.equal(linesOf(was), 'Wedding\nBirthday'); assert.equal(linesOf(undefined), '');
  assert.deepEqual(slabsOf('26-50\n1-25\n51-'), { slabs: [[1, 25], [26, 50], [51, null]], problem: null });
  assert.match(slabsOf('1-25\n30-50').problem!, /gap or overlap/); assert.match(slabsOf('1-25\n26-\n1001-').problem!, /Only the last/); assert.match(slabsOf('abc').problem!, /from-to/); assert.match(slabsOf('30-20').problem!, /ends before/);
  assert.equal(slabLines([[1, 25], [26, null]]), '1-25\n26-');
  assert.deepEqual(withStaffing(undefined, 'Buffet', 'Server', '40'), { Buffet: { Server: 40 } });
  assert.deepEqual(withStaffing({ Buffet: { Server: 40 } }, 'Buffet', 'Server', ''), {});
  assert.deepEqual(staffingRows({ Buffet: { Server: 40 } }, ['Buffet'], [{ id: 'r', name: 'Server' }, 'Chef']), [['Buffet', 'Server', 40], ['Buffet', 'Chef', '']]);
  assert.equal(sum([{ amount: 100 }, { amount: 250 }]), 350); assert.equal(sum(undefined), 0);
  assert.deepEqual(fromHash('#/bookall?cat=money&ckind=event_plan'), { tab: 'money', kind: 'event_plan' }); assert.deepEqual(fromHash('#/bookall?cat=nope&ckind=x'), { tab: 'overview', kind: '' });
  assert.equal(TABS.length, 6); assert.equal(LISTS.length, 9);
});
