import test from 'node:test'; import assert from 'node:assert/strict';
import { bankRows, settlementRows } from '../src/bankRows';
test('lines from a bank file: date, text and rupees in any order', () => {
  const { rows, left } = bankRows('Date,Text,Amount\n15/12/2026,NEFT setl_123,"12,500.00"\n2026-12-16;Paytm payout;₹99.5\n\n5-1-27\tUPI\t100\nno amount, 15/12/2026');
  assert.deepEqual(rows, [{ date: '2026-12-15', amount: 1250000, text: 'NEFT setl_123' }, { date: '2026-12-16', amount: 9950, text: 'Paytm payout' }, { date: '2027-01-05', amount: 10000, text: 'UPI' }]); assert.equal(left, 2);
});
test('a settlement file: what can not be read for sure is named, not dropped', () => {
  const { rows, left } = settlementRows('orderId, amount\nord_1, 499\nord_2, 1,499.00\nord_3, "1,499.00", razorpay\nord_4;₹12,34,567.50;x\nord_5\t99.5\n\nord_6, 250, 2026-12-26, captured\nord_7, free\nord_8\nord_9, 1,499, razorpay\nord_10, 250, 100, captured');
  assert.deepEqual(rows, [['ord_1', 49900], ['ord_3', 149900], ['ord_4', 123456750], ['ord_5', 9950], ['ord_6', 25000], ['ord_10', 25000]].map(([orderId, amount]) => ({ orderId, amount })));
  assert.deepEqual(left.map(x => x.line), [3, 9, 10, 11]);      // ord_2 could be 1 rupee and another column
  assert.deepEqual(settlementRows('ord_1, 1,499\n1,2,3').rows, [{ orderId: '1', amount: 200 }]);
});

test('with money out: a minus, brackets or Dr make a line negative, without it they are left out as before', () => {
  const raw = '27/12/2026,NEFT UTR12345,-500.00\n27/12/2026,IMPS UTR99,(1200)\n27/12/2026,UPI UTR77,300.00,Dr\n27/12/2026,setl_1,100.00,Cr';
  assert.deepEqual(bankRows(raw, true).rows.map(r => r.amount), [-50000, -120000, -30000, 10000]);
  assert.deepEqual(bankRows(raw).rows.map(r => r.amount).filter(n => n < 0), []);
});
