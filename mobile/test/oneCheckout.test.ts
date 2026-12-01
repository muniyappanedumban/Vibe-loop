import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
// Row 684 one checkout: the app never names or picks a gateway; the server chooses (vibeloop5 8cd1d4e0).
test('no gateway chooser, no provider sent, no gateway names shown', () => {
  for (const f of ['src/screens/Money2.tsx', 'src/screens/Hub.tsx', 'src/screens/Payments.tsx', 'src/screens/Money.tsx']) {
    const s = __RFS(f, 'utf8');
    assert.doesNotMatch(s, /provider: ?(prov|'razorpay'|'cashfree')/, f);
    assert.doesNotMatch(s, /label="(Razorpay|Cashfree)"/, f);
  }
  const m = __RFS('src/screens/Money2.tsx', 'utf8');
  assert.doesNotMatch(m, /PAY WITH/); assert.match(m, /PAY SECURELY/); assert.match(m, /<PayMethods \/>/);
});
