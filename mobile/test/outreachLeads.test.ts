import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');

test('Ads Manager app Leads shows RAJI Outreach leads, hidden when the server refuses (rjiOutreach OFF)', () => {
  const s = src('../src/ads/outreachLeads.tsx');
  assert.match(s, /\/rji\/outreach\/leads/);
  assert.match(s, /catch\(\(\) => \{ if \(live\) setItems\(null\)/);
  assert.match(s, /if \(!items\) return null/);
  for (const k of ['replied', 'waiting', 'stopped']) assert.match(s, new RegExp(`${k}:`));
  assert.match(src('../src/ads/readScreens.tsx'), /<OutreachLeads \/>/);
  assert.match(src('../src/screens/Business.tsx'), /!noAccount\(l\.err\) \? <OutreachLeads \/>/);   // BusinessLeads, the screen the app opens
  assert.doesNotMatch(s, /@\{l\.handle\}/);   // the server's handle already starts with @
});
test('Ads Manager website Leads page shows the same list, hidden on refusal', () => {
  const w = src('../../web/src/pages.tsx');
  assert.match(w, /api<\{ items: OutreachLead\[\] \}>\('\/rji\/outreach\/leads'\)\.catch\(\(\) => null\)/);
  assert.match(w, /<OutreachLeads \/>\n    <\/section>/);
});
