import test from 'node:test'; import assert from 'node:assert/strict';
import { bankRows } from '../src/bankRows';
test('lines from a bank file: date, text and rupees in any order', () => {
  const { rows, left } = bankRows('Date,Text,Amount\n15/12/2026,NEFT setl_123,"12,500.00"\n2026-12-16;Paytm payout;₹99.5\n\n5-1-27\tUPI\t100\nno amount, 15/12/2026');
  assert.deepEqual(rows, [{ date: '2026-12-15', amount: 1250000, text: 'NEFT setl_123' }, { date: '2026-12-16', amount: 9950, text: 'Paytm payout' }, { date: '2027-01-05', amount: 10000, text: 'UPI' }]); assert.equal(left, 2);
});
