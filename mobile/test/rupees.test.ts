// UX gap 38 (26 Dec): one helper for "₹1,234" / "₹1,234.50" (two decimals only when there are paise), used by bills, fees and receipts.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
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
test('no screen writes an amount with its own formula that can show "₹99.5" or drop the paise', () => {
  const bad: string[] = [];
  const walk = (d: string) => { for (const f of readdirSync(d, { withFileTypes: true })) {
    const p = `${d}/${f.name}`;
    if (f.isDirectory()) walk(p);
    else if (/\.tsx?$/.test(f.name) && !p.endsWith('/lib/locale.ts')) readFileSync(p, 'utf8').split('\n').forEach((l, i) => {
      if (/₹\$?\{\(+[^{}]*\/ 100\)\.(toLocaleString|toFixed\(0)|₹\$?\{num\([^{}]*\/ 100, [23]\)|₹\$?\{Math\.round\([^{}]*\/ 100\)\}/.test(l)) bad.push(`${p}:${i + 1}`);
    });
  } };
  walk(new URL('../src', import.meta.url).pathname);
  assert.deepEqual(bad, []);
});
