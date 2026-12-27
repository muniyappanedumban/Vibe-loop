import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { billName, billPage, billPath, billWay, listPath, takesBills } from '../src/lib/bills.ts';
const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
test('the copy for others is asked for by name, and a file name holds no path', () => {
  assert.equal(billPath('back:rf/1', 'png', 'share'), '/me/transactions/back%3Arf%2F1/file?format=png&copy=share');
  assert.equal(billName('back:../x', 'pdf'), 'loopvib-bill-back----x.pdf');
  const f = src('lib/billFile.ts'); for (const fn of ['shareBill', 'sendBill']) assert.match(f.split(`function ${fn}`)[1].split('export ')[0], /take\(id, format, 'share'\)/, fn);
});
test('the list asks only for what was chosen', () => {
  assert.equal(listPath({}), '/me/transactions'); assert.equal(listPath({ month: '2026-12', q: ' a b ', state: 'paid' }), '/me/transactions?month=2026-12&state=paid&q=a%20b');
});
test('in an encrypted chat only a photo goes by the sealed way; the rest is left to the chat, which stops or asks', () => {
  assert.equal(billWay('box', 'png', true), 'sealed'); for (const [s, f, m] of [['box', 'pdf', true], ['box', 'png', false], ['v3', 'png', true], [null, 'png', true]] as const) assert.equal(billWay(s, f, m), 'chat');
});
test('a chat that takes no words is not offered', () => { assert.equal(takesBills({}), true); assert.equal(takesBills({ canPost: false }), false); assert.equal(takesBills({ request: true }), false); });
test('the button under a message leads to the same order, also while the new page is off', () => {
  assert.deepEqual(billPage({ order: 'sor_1' }, true), { name: 'ShopOrder', params: { id: 'sor_1' } }); assert.deepEqual(billPage({ bill: 'back:r1' }, true), { name: 'Transaction', params: { id: 'back:r1' } });
  assert.deepEqual(billPage({ bill: 'ord_1' }, false), { name: 'MyReceipt', params: { oid: 'ord_1' } }); assert.equal(billPage({ bill: 'back:r1' }, false).name, 'Payments');
});
test('one page, not a third list: Transactions is the Receipts tab', () => {
  assert.match(src('screens/MyReceipts.tsx'), /export const Transactions = MyReceipts;/); assert.match(src('screens/MyReceipts.tsx'), /useSwitch\('transactions'\) \? <TransactionsBody/);
});
test('txLines: our words for known lines, the server name for others, GST only as the bill says it', async () => {
  const { lineName, gstRows } = await import('../src/lib/bills.ts'); const t = (_k: string, en: string) => en;
  assert.equal(lineName({ key: 'fee', name: 'LoopVib fee' }, t), 'Platform fee'); assert.equal(lineName({ key: 'night', name: 'Night' }, t), 'Night'); assert.equal(lineName({ key: 'item', name: 'Monthly plan' }, t), 'Monthly plan');
  assert.deepEqual(gstRows(null, t), []); assert.deepEqual(gstRows({ tax: 0, taxable: 100 }, t), []);
  assert.deepEqual(gstRows({ tax: 18, taxable: 100, cgst: 9, sgst: 9, igst: 0 }, t), [['CGST', 9], ['SGST', 9]]); assert.deepEqual(gstRows({ tax: 18, taxable: 100, igst: 18 }, t), [['IGST', 18]]); assert.deepEqual(gstRows({ tax: 5, taxable: 95 }, t), [['GST in it', 5]]);
});
test('what happened: our words, unknown steps left out, being checked never reads as paid', async () => {
  const { stepRows } = await import('../src/lib/bills.ts'); const t = (_k: string, en: string) => en;
  const r = stepRows({ steps: [{ key: 'started', at: 1 }, { key: 'sent', at: 2 }, { key: 'checking', at: null }, { key: 'new_word', at: 3 }] }, t);
  assert.deepEqual(r.map(x => x.key), ['started', 'sent', 'checking']); assert.equal(r[2].good, false); assert.match(r[2].say, /isn’t confirmed/); assert.doesNotMatch(r.map(x => x.say).join(' '), /paid/i);
  assert.equal(stepRows({ steps: [{ key: 'refunded', at: 4, amount: 5000 }] }, t)[0].amount, 5000);
  assert.deepEqual(stepRows({}, t), []);
});
