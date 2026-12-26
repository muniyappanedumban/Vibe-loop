import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fromForm, readRows, toForm, type RowCol } from '../src/listRows.ts';
import { actionWords, codeWord, detailWords } from '../src/plainWords.ts';
import { settingsProblem, toPaise } from '../src/bizApi.ts';

const cols: RowCol[] = [{ k: 'category', label: 'Kind', need: true }, { k: 'rateBps', label: 'Rate', kind: 'percent', need: true }, { k: 'price', label: 'Price', kind: 'rupees' }, { k: 'from', label: 'From', kind: 'date' }, { k: 'kinds', label: 'Kinds', kind: 'list' }, { k: 'on', label: 'On', kind: 'yesno' }];

test('a line goes to the boxes and back without a change', () => {
  const row = { category: 'ticket', rateBps: 1850, price: 9950, from: Date.parse('2027-01-01T00:00:00+05:30'), kinds: ['a', 'b'], on: true };
  const f = toForm(row, cols); assert.equal(f.rateBps, '18.5'); assert.equal(f.price, '99.5'); assert.equal(f.from, '2027-01-01'); assert.equal(f.kinds, 'a, b');
  assert.deepEqual(fromForm(f, cols, 1), { row });
});
test('what is missing or wrong is said in words, with the line', () => {
  assert.deepEqual(readRows([{ category: 'ticket', rateBps: '18' }, { category: 'trip' }], cols), { problem: 'Line 2, Rate: fill this in.' });
  assert.deepEqual(readRows([{ category: 'x', rateBps: 'much' }], cols), { problem: 'Line 1, Rate: type a number.' });
  assert.deepEqual(readRows([{ category: 'x', rateBps: '5', from: '2027-13-40' }], cols), { problem: 'Line 1, From: choose a date.' });
});
test('an empty line is left out, and a kept line knows which one it was', () => {
  const r = readRows([{ category: '', rateBps: '' }, { '#': '3', category: 'trip', rateBps: '5' }], cols);
  assert.ok('rows' in r); assert.equal(r.rows.length, 1); assert.equal(r.rows[0].was, 3);
});
test('codes of the server are shown as words; ids, handles and sentences stay', () => {
  for (const [a, b] of [['on_hold', 'On hold'], ['kyc', 'KYC'], ['foodOrders', 'Food orders'], ['super_admin', 'Platform admin'], ['razorpay', 'Razorpay'], ['gst_refund', 'GST refund'], ['PENDING_REVIEW', 'Pending review'], ['UPI', 'UPI'], ['usr_riya', 'usr_riya'], ['@riya.makes', '@riya.makes'], ['iPhone', 'iPhone'], ['Two people needed', 'Two people needed'], ['p_81f2', 'p_81f2'], ['', '']]) assert.equal(codeWord(a), b);
});
test('Business API prices are typed in rupees and kept in paise', () => {
  const ok = { perKeyDay: '100', perMinute: '10', keysPerOrg: '5', msgPaise: '0.35', monthPaise: '' };
  assert.equal(settingsProblem(ok), null); assert.equal(toPaise('0.35'), 35); assert.equal(toPaise(' '), null);
  assert.match(settingsProblem({ ...ok, msgPaise: '0.355' })!, /rupees/); assert.match(settingsProblem({ ...ok, msgPaise: '2000' })!, /1,000/);
});
test('no page asks staff to write a list as code text', () => {
  for (const n of ['FinanceNext', 'RightsRegistry']) assert.doesNotMatch(readFileSync(new URL(`../src/pages/${n}.tsx`, import.meta.url), 'utf8'), /JSON\.parse|List of \{|code form/);
});
test('the history says what was done in words, and leaves names, ids, addresses, files and sentences alone', () => {
  assert.equal(actionWords('price.draft'), 'Price draft'); assert.equal(actionWords('kyc.approve'), 'KYC approve'); assert.equal(actionWords('kill_on'), 'Kill on');
  assert.equal(detailWords("jobs.home_help {'slab': {'type': 'per_unit', 'unit': 500}, 'active': False}"), 'Jobs home help slab: type: per unit, unit: 500, active: no');
  assert.equal(detailWords("windows: {'reach': {'clickDays': 7}}; goalsOn: ['Video views', 'leads']"), 'windows: reach: click days: 7; goals on: Video views, leads');
  assert.equal(detailWords('read_only=adreview.read,config.read'), 'Read only: Adreview read, Config read');
  for (const x of ["It doesn't open {yet}", '@riya.makes', 'riya.makes@example.com', 'https://loopvib.example/a/b.png', 'vibeloop-audit.csv', 'usr_abcdef', 'ord_9f2c', 'Refund of ₹1,200 for order 14']) assert.equal(detailWords(x), x);
});
