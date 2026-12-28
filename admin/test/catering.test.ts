// Catering & Events tab set: the pure words and sums (src/catering.ts), against the shapes of backend/app/catering_routes.py. Server routes are vibeloop5's.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { dayMs, footerOf, fromHash, idFor, kindQs, kindWord, linesOf, nameIn, namesOf, payWords, providerWord, shown, slabLines, slabsOf, staffingRows, stateWord, stepsFor, storePaper, sum, withFooter, withShown, withStaffing, LISTS, MODULES, PAPERS, STATE_WORDS, STEPS, TABS } from '../src/catering';

test('every booking state and every step has plain words; the steps a state allows follow the server', () => {
  for (const s of ['asked', 'quoteNeed', 'quoteSent', 'approval', 'pay', 'paying', 'yes', 'prep', 'ready', 'going', 'came', 'cancelAsk', 'cancelled', 'refundDue', 'refunded', 'disputed', 'no', 'missed']) assert.ok(STATE_WORDS[s], s);
  assert.equal(stateWord('unknownX'), 'unknownX'); assert.equal(stateWord('pay', 'Advance due'), 'Advance due');
  for (const [k, l, why] of STEPS) assert.ok(k && l && why);
  assert.deepEqual(stepsFor('pay', true), ['outsideYes', 'outsideNo', 'cancel']);      // the customer said paid: staff confirm or not
  assert.deepEqual(stepsFor('pay', false), ['cancel']);
  assert.deepEqual(stepsFor('refundDue', false), ['refunded']);
  assert.deepEqual(stepsFor('disputed', false), ['refund', 'disputeClose', 'cancel']);
  assert.deepEqual(stepsFor('came', false), ['refund']); assert.deepEqual(stepsFor('cancelled', false), ['refund']);
  assert.deepEqual(stepsFor('refunded', false), []);
  assert.equal(providerWord('sent', 'Send the GST paper'), 'Under review · more info asked'); assert.equal(providerWord('open'), 'Approved');
  assert.equal(kindWord('event_plan'), 'Event planner'); assert.equal(kindQs(''), ''); assert.equal(kindQs('catering'), '&kind=catering');
  assert.equal(payWords(null), 'Nothing paid yet'); assert.equal(payWords({ said: { advance: 1 }, confirmed: {} }), 'advance said'); assert.equal(payWords({ said: { advance: 1, final: 1 }, confirmed: { advance: 1 }, outsideOk: true }), 'advance confirmed; final said; paid outside, confirmed by staff');
  assert.equal(storePaper({ paper: 'fssai', name: 'FSSAI licence', how: 'needed', state: 'right' }), 'FSSAI licence (needed): right'); assert.equal(storePaper({ paper: 'gstin' }), 'gstin: not given');
});

test('name lists: a dict keeps ids by name and makes ids for new names; a list is names only; bands must touch', () => {
  const was = { wedding: 'Wedding', birthday: 'Birthday' };
  assert.deepEqual(namesOf('Wedding\n\n birthday \nPooja at home\nwedding\nPooja at home', was, 'dict'), { wedding: 'Wedding', birthday: 'birthday', pooja_at_home: 'Pooja at home' });   // a retyped name keeps its id and the typed casing
  assert.deepEqual(namesOf('South Indian\nChettinad\nsouth indian', ['x'], 'list'), ['South Indian', 'Chettinad']);
  assert.equal(idFor('Pooja at home', new Set(['pooja_at_home'])), 'pooja_at_home2'); assert.equal(idFor('!!!', new Set()), 'x'); assert.equal(idFor('a'.repeat(30), new Set()).length, 20);
  assert.equal(linesOf(was), 'Wedding\nBirthday'); assert.equal(linesOf(['a', 'b']), 'a\nb'); assert.equal(linesOf(undefined), ''); assert.equal(nameIn(was, 'wedding'), 'Wedding'); assert.equal(nameIn(was, 'zzz'), 'zzz');
  assert.deepEqual(slabsOf('26-50\n1-25\n51-'), { slabs: [[1, 25], [26, 50], [51, null]], problem: null });
  assert.match(slabsOf('1-25\n30-50').problem!, /gap or overlap/); assert.match(slabsOf('1-25\n26-\n1001-').problem!, /Only the last/); assert.match(slabsOf('abc').problem!, /from-to/); assert.match(slabsOf('30-20').problem!, /ends before/); assert.match(slabsOf('').problem!, /Between 1 and 20/);
  assert.equal(slabLines([[1, 25], [26, null]]), '1-25\n26-');
  assert.deepEqual(withStaffing(undefined, 'buffet', 'server', '40'), { buffet: { server: 40 } }); assert.deepEqual(withStaffing({ buffet: { server: 40 } }, 'buffet', 'server', ''), {}); assert.equal(withStaffing(undefined, 'buffet', 'server', '99999').buffet.server, 10000);
  assert.deepEqual(staffingRows({ buffet: { server: 40 } }, { buffet: 'Buffet' }, { server: 'Server', chef: 'Chef' }), [['buffet', 'server', 40], ['buffet', 'chef', '']]);
  assert.equal(sum([{ amount: 100 }, { amount: 250 }]), 350); assert.equal(sum(undefined), 0);
  assert.equal(dayMs('2026-12-28'), Date.parse('2026-12-28T00:00:00+05:30')); assert.equal(dayMs('2026-12-28', true)! - dayMs('2026-12-28')!, 86_400_000); assert.equal(dayMs('nope'), null);
  assert.deepEqual(fromHash('#/bookall?cat=money&ckind=event_plan'), { tab: 'money', kind: 'event_plan' }); assert.deepEqual(fromHash('#/bookall?cat=nope&ckind=x'), { tab: 'overview', kind: '' });
  assert.equal(TABS.length, 7); assert.equal(LISTS.length, 9);
});

test('licences: shown per module and paper; a footer needs text to be on', () => {
  const l = withShown(undefined, 'catering', 'fssai', true); assert.equal(shown(l, 'catering', 'fssai'), true); assert.equal(shown(l, 'catering', 'gstin'), false); assert.equal(shown(withShown(l, 'catering', 'fssai', false), 'catering', 'fssai'), false);
  assert.deepEqual(footerOf(undefined, 'shop'), { text: '', on: false });
  assert.deepEqual(withFooter(undefined, 'catering', { on: true }), { catering: { text: '', on: false } });
  const f = withFooter(undefined, 'catering', { text: '  Badges show  papers staff checked. ' }); assert.equal(f.catering.text, 'Badges show papers staff checked. '); assert.equal(f.catering.on, false);
  assert.equal(withFooter(f, 'catering', { on: true }).catering.on, true); assert.equal(withFooter(f, 'catering', { text: 'x'.repeat(700) }).catering.text.length, 600);
  assert.equal(MODULES.length, 4); assert.ok(PAPERS.some(([k]) => k === 'fssai'));
});
