import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
// Row 684 one checkout: the app never names or picks a gateway; the server chooses (vibeloop5 8cd1d4e0).
test('no gateway chooser, no provider sent, no gateway names shown', () => {
  for (const f of ['src/screens/Money2.tsx', 'src/screens/Hub.tsx', 'src/screens/Payments.tsx', 'src/screens/Money.tsx']) {
    const s = readFileSync(f, 'utf8');
    assert.doesNotMatch(s, /provider: ?(prov|'razorpay'|'cashfree')/, f);
    assert.doesNotMatch(s, /label="(Razorpay|Cashfree)"/, f);
  }
  const m = readFileSync('src/screens/Money2.tsx', 'utf8');
  assert.doesNotMatch(m, /PAY WITH/); assert.match(m, /PAY SECURELY/); assert.match(m, /<PayMethods \/>/);
});
