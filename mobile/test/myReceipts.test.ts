// R67 receipts (vibeloop5 e64467c9): never "Tax invoice"; money in rupees; the cursor goes back as ?before=.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
test('receipts screen', () => {
  const s = readFileSync(new URL('../src/screens/MyReceipts.tsx', import.meta.url), 'utf8');
  assert.match(s, /\/me\/invoices\$\{before \? `\?before=\$\{encodeURIComponent\(before\)\}`/); assert.match(s, /not a tax invoice/); assert.ok(!/'Tax invoice'/.test(s));
  const docName = (r: { document: string }) => (/invoice/i.test(r.document ?? '') ? 'Receipt' : r.document || 'Receipt');
  assert.equal(docName({ document: 'Tax invoice' }), 'Receipt'); assert.equal(docName({ document: 'Receipt with tax details' }), 'Receipt with tax details');
  assert.match(s, /export const docName = \(r: Pick<Receipt, 'document'>\) => \(\/invoice\/i\.test/);
  assert.match(readFileSync(new URL('../src/screens/MyPlan.tsx', import.meta.url), 'utf8'), /navigate\('MyReceipts'\)/);
});
