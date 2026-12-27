import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');

test('Ads Manager entry: a new person lands on the business sign-up, an advertiser on the Ads pages', () => {
  assert.match(src('../src/ads/section.ts'), /adsEntryRoute = \(advertiser: boolean\) => \(advertiser \? 'AdsMore' : 'Business'\)/);
});
test('the entry shows on the switch alone (not only for advertisers), in Profile, Settings and Earn', () => {
  const s = src('../src/ads/section.ts');
  assert.match(s, /adsManagerApp === true && sectionOn\('Business', f\)/);
  assert.match(s, /return \{ show: on,/); assert.match(s, /const open = [^]*loadAccount\(\)[^]*adsEntryRoute\(has\)/); assert.doesNotMatch(s, /useEffect/);      // asked at the press, not at every page
  assert.match(src('../src/screens/Money.tsx'), /onPress=\{\(\) => ads\.open\(navigation\)\}/);
  assert.match(src('../src/screens/Earn.tsx'), /ads\.show \? <Card[^]*ads\.open\(navigation\)/);
  assert.match(src('../src/screens/MeSections.tsx'), /key: 'ads', label: 'Ads Manager'[^\n]*route: 'Business', label: 'Ads Manager'/);
  assert.match(src('../src/screens/SettingsFinder.tsx'), /t: 'Ads Manager'[^\n]*route: 'Business'/);
});
test('any personal account can start advertising; switching account mode stays optional', () => {
  const b = src('../src/screens/Business.tsx');
  assert.match(b, /any_account_can_advertise/);
  assert.match(b, /navigation\.navigate\('AccountMode'\)/);
});
test('RAJI helps inside Ads Manager only while rji and rjiAds are ON', () => {
  const b = src('../src/screens/Business.tsx');
  assert.match(b, /rji === true && \(x\.cfg\.features as any\)\?\.rjiAds === true/);
  assert.match(b, /rjiAds \? <Card[^\n]*navigate\('RjiAds'\)/);
});
