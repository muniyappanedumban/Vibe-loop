import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = (f: string) => readFileSync(`src/screens/${f}.tsx`, 'utf8');
// off = the card isn't drawn and asks the server nothing (27 Dec, with backend/tests/test_doors_money.py)
test('each money card waits for its own switch', () => {
  const s = src('MyWallet');
  for (const k of ['payReminder', 'upiAppMemory', 'counterQr', 'savedPayees', 'sellerStatement', 'walletGoals', 'familySpends']) {
    const card = s.split(/^(?=function )/m).find(x => x.includes(`const on = useSwitch('${k}')`)); assert.ok(card, k);
    assert.match(card, /if \(!on\) return null;/, k); for (const g of card.matchAll(/useGet<.*?>\((\w+),/g)) assert.equal(g[1], 'on', k);
  }
  const gst = s.split(/^(?=function )/m).find(x => x.includes("useSwitch('gstinCheck')"))!;
  assert.match(gst, /split = useSwitch\('supplySplit'\)/); assert.match(gst, /if \(!chk && !split\) return null;/); assert.match(gst, /\{chk \? <>/); assert.match(gst, /\{split \? <>/);
  assert.match(src('MyReceipts'), /badgeOn = useSwitch\('trustBadge'\)/);
});
test('who sees my spending is listed with a way to stop it', () => {
  const s = src('MyWallet'); assert.match(s, /sharedWith\?\.map/); assert.match(s, /family\/share', \{ handle: x, on: false \}/);
});
