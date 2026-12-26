// UX gap 38 (26 Dec): one helper for "₹1,234" / "₹1,234.50" (two decimals only when there are paise), used by bills, fees and receipts.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { rupees } from '../src/lib/locale.ts';

test('whole rupees show no decimals, paise always two', () => {
  assert.equal(rupees(123400), '₹1,234');
  assert.equal(rupees(1250), '₹12.50');
  assert.equal(rupees(1205), '₹12.05');
  assert.equal(rupees(12345678900), '₹12,34,56,789');
  assert.equal(rupees(0), '₹0');
});
test('nothing known is a dash; another currency keeps its code', () => {
  assert.equal(rupees(null), '—'); assert.equal(rupees(undefined), '—');
  assert.equal(rupees(500, 'USD '), 'USD 5');
});
