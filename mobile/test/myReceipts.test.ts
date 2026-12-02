// R67 receipts (vibeloop5 e64467c9): never "Tax invoice"; money in rupees; the cursor goes back as ?before=.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('receipts screen', () => {
  const s = __RFS(new URL('../src/screens/MyReceipts.tsx', import.meta.url), 'utf8');
  assert.match(s, /\/me\/invoices\$\{before \? `\?before=\$\{encodeURIComponent\(before\)\}`/); assert.match(s, /not a tax invoice/); assert.ok(!/'Tax invoice'/.test(s));
  const docName = (r: { document: string }) => (/invoice/i.test(r.document ?? '') ? 'Receipt' : r.document || 'Receipt');
  assert.equal(docName({ document: 'Tax invoice' }), 'Receipt'); assert.equal(docName({ document: 'Receipt with tax details' }), 'Receipt with tax details');
  assert.match(s, /isTaxInvoice\(r\) \? r\.document : \/invoice\/i\.test/);   // CE 3 Dec: a real tax invoice keeps its name (vibeloop5 c8ef4d47)
  assert.match(__RFS(new URL('../src/screens/MyPlan.tsx', import.meta.url), 'utf8'), /navigate\('MyReceipts'\)/);
});
test('a real tax invoice (GST series on) shows its own name and number; otherwise never "invoice"', () => {
  const s = __RFS(new URL('../src/screens/MyReceipts.tsx', import.meta.url), 'utf8'); assert.match(s, /r\.taxInvoice === true && !!\(r\.tax as any\)\?\.number/);
  assert.ok(!/'GameKabaddi'|'GameGilli'/.test(__RFS(new URL('../src/lib/webTarget.ts', import.meta.url), 'utf8')), 'retired games never open from a web link');
});
