import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { extraShown, SECTION_SWITCH, NEVER_SWITCHED, sectionOn, navShown, OPT_IN_ROUTES, MONEY_STAYS_REACHABLE } from '../src/lib/sectionSwitches';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('a section is on unless its switch is explicitly off', () => {
  assert.equal(sectionOn('Duet', {}), true);
  assert.equal(sectionOn('Duet', { duets: false }), false);
  assert.equal(sectionOn('SignIn', { duets: false }), true);
  assert.equal(sectionOn('Unknown', undefined), true);
});
test('account, safety and money-owed screens are never behind a switch', () => {
  for (const r of NEVER_SWITCHED) assert.equal(SECTION_SWITCH[r], undefined, r);
});
test('every switched route is a real stack route, and Gate reads the switch', () => {
  const app = __RFS('App.tsx', 'utf8') + __RFS('src/screens/extras/index.ts', 'utf8');
  for (const r of Object.keys(SECTION_SWITCH)) assert.match(app, new RegExp(`[{ ,]${r}[,:\\s}]`), r);
  assert.match(__RFS('src/components/Gate.tsx', 'utf8'), /pageOpen\(s\.cfg as any, key\)/); assert.match(__RFS('src/lib/openDoor.ts', 'utf8'), /sectionOn\(key/);
});
test('discover off hides the Explore tab only', () => {
  const nav = ['Home', 'Explore', 'Create', 'Motion', 'Profile'].map(key => ({ key, enabled: true }));
  assert.equal(nav.filter(n => navShown(n, {})).length, 5);
  assert.deepEqual(nav.filter(n => navShown(n, { discover: false })).map(n => n.key), ['Home', 'Create', 'Motion', 'Profile']);
  assert.equal(navShown({ key: 'Home', enabled: false }, {}), false);
  assert.match(__RFS('src/lib/config.ts', 'utf8'), /navShown\(n, cfg\.features\)/);
});
test('Nearby and Orbit stay hidden unless the admin turns nearby on', () => {
  for (const r of ['Nearby', 'Orbit']) { assert.equal(sectionOn(r, {}), false); assert.equal(sectionOn(r, undefined), false); assert.equal(sectionOn(r, { nearby: true }), true); }
});
test('first release: no ads and no payments means Ads Manager, boosts and money screens are unreachable', () => {
  for (const r of ['Business', 'BusinessCampaignNew', 'BusinessCampaign', 'BusinessLeads', 'BoostCreate', 'Boosts', 'BoostDetail', 'Stash']) {
    assert.equal(sectionOn(r, {}), false, r + ' with no config');
    assert.equal(sectionOn(r, { money: false, ads: false }), false, r);
  }
  for (const r of ['Business', 'AdsMore', 'AdsReports', 'AdsAi']) assert.equal(sectionOn(r, { money: true, ads: true }), false, r + ': the Ads Manager main switch decides, also once money and ads are on');
  for (const r of ['RjiAi', 'RjiSettings', 'RjiStudio']) { assert.equal(sectionOn(r, {}), false, r); assert.equal(sectionOn(r, { rji: true }), true, r); }
  for (const r of ['Business', 'BusinessCampaignNew', 'BusinessCampaign', 'BusinessLeads', 'AdsMore']) assert.equal(sectionOn(r, { adsManagerApp: true, money: false, ads: false }), true, r + ' opens on the Ads Manager switch alone');
  assert.equal(sectionOn('BoostCreate', { adsManagerApp: true, money: false }), false, 'boosting spends money: still closed');
  for (const r of MONEY_STAYS_REACHABLE) { assert.equal(sectionOn(r, {}), true, r + ' stays reachable'); assert.equal(OPT_IN_ROUTES[r], undefined, r); }
  const x = __RFS('src/screens/Extras.tsx', 'utf8');
  assert.match(x, /keep\('Business'\) && sectionOn\('Business', feats\)/); assert.match(x, /keep\('Boosts'\) && sectionOn\('Boosts', feats\)/);
  assert.match(__RFS('src/components/Gate.tsx', 'utf8'), /pageOpen\(s\.cfg as any, key\)/); assert.match(__RFS('src/lib/openDoor.ts', 'utf8'), /sectionOn\(key/);
});
test('brand enquiries follow the server switch name brandEnquiries (not brandEnquiry)', () => {
  assert.equal(SECTION_SWITCH.BrandEnquiries, 'brandEnquiries'); assert.equal(SECTION_SWITCH.WorkWithMe, 'brandEnquiries');
  assert.equal(sectionOn('BrandEnquiries', { brandEnquiries: false }), false);
  assert.ok(!Object.values(SECTION_SWITCH).includes('brandEnquiry'));
});

test('Extras: an entry without a switch is listed, a switched-off add-on or section is not', () => {
  assert.equal(extraShown({ route: 'Balance' }, { glow: {} }, {}), true);          // crashed the whole Glow Extras page (3 Dec)
  assert.equal(extraShown({ route: 'Balance' }, undefined, undefined), true);
  assert.equal(extraShown({ route: 'Kudos', flag: 'glow.kudos' }, { glow: { kudos: false } }, {}), false);
  assert.equal(extraShown({ route: 'CreatorTools', flag: 'glow.creatorTools' }, {}, { creatorTools: false }), false);
});
test('no row of More in Glow or More in Hush leads to a page that says it is switched off', () => {      // found on the phone, 26 Dec
  const rows = ['LocalBuzz', 'AskOrShare', 'SafeSearch', 'RegionalHoods', 'MoveChats', 'FileTransfer', 'ChatBackup', 'ProfileOptions']; const src = __RFS('src/screens/extras/index.ts', 'utf8') + __RFS('src/screens/Addons.tsx', 'utf8');
  for (const route of rows) { const flag = new RegExp(`route: '${route}'[^}]*flag: '([\\w.]+)'`).exec(src)?.[1]; assert.equal(extraShown({ route, flag }, { glow: {}, hush: {} }, {}), false, route); }
  const shown = (route: string, f: Record<string, boolean>) => extraShown({ route }, {}, f);
  assert.equal(shown('AskOrShare', { linkPosts: true, questionPosts: false }), true, 'one of the two kinds is enough'); assert.equal(shown('LocalBuzz', { businessBuzz: true }), true); assert.equal(shown('ProfileOptions', { hideMetrics: true }), true);
  const page = __RFS('src/screens/AskOrShare.tsx', 'utf8'); assert.match(page, /both \|\| qOn === lOn \? asked : qOn \? 'question' : 'link'/); assert.match(page, /\{both \? <View/);
});
