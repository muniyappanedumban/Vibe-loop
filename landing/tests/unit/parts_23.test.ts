// @ts-expect-error: node's own types aren't in this website's settings; the test runs in node
import { readFileSync } from 'node:fs';
import { expect, test } from 'vitest';
import { FEATURES } from '../../src/content/features';
import { llmsTxt } from '../../src/seo/llms';
import { FEATURE_SLUGS } from '../../src/pages/Features';
import { readLook, shownFeatures, stepNow, withText } from '../../src/lib/siteLook';
import routes from '../../src/content/routes.json';
const lift = FEATURES.find(f => f.slug === 'lift')!, games = FEATURES.find(f => f.slug === 'games')!, glow = FEATURES.find(f => f.slug === 'glow')!;
const read = (p: string): string => readFileSync(`../${p}`, 'utf8');      // the tests run in landing/
const pageText = read('landing/src/pages/Features.tsx'), adminText = read('admin/src/pages/SiteLook.tsx'), shotsText = read('landing/src/content/appShots.ts'), homeText = read('landing/src/pages/Home.tsx'), lines = read('backend/app/data/switch_lines.json');

test('a part that is off, or not known, is never told as if it worked today', () => {
  expect(withText(null, lift).soon).toBe(true);      // no answer from the server
  expect(withText(readLook([], 'landing', 1, {}), lift).soon).toBe(true); expect(withText(readLook([], 'landing', 1, { lift: false }), lift).soon).toBe(true); expect(withText(readLook([], 'landing', 1, { lift: 'yes' }), lift).soon).toBe(true);
  expect(withText(readLook([], 'landing', 1, { lift: true }), lift).soon).toBe(false);
  expect(stepNow(readLook([], 'landing', 1, { game_akhada: true }), games)).toBe(false);      // one of several is enough
  expect(withText(null, glow)).toBe(glow); expect(readLook([{ key: 'landing' }], 'landing', 1)).toBe(null);
});
test('staff can hold a part back or hide it, also while its switch is on', () => {
  const look = readLook([{ key: 'landing', look: { stepFeatures: ['lift', 3], hideFeatures: ['games'] } }], 'landing', 1, { lift: true, game_akhada: true });
  expect(withText(look, lift).soon).toBe(true); expect(shownFeatures(look, FEATURES).map(f => f.slug)).not.toContain('games');
});
test('every part is in one group, has its page and its place in admin; every named part exists', () => {
  const page = pageText.split('const GROUPS')[1].split('];')[0]; const grouped = [...page.matchAll(/slugs: \[([^\]]+)\]/g)].flatMap(m => [...m[1].matchAll(/'([a-z-]+)'/g)].map(x => x[1]));
  expect([...grouped].sort()).toEqual([...FEATURE_SLUGS].sort());
  for (const f of FEATURES) { expect(routes.some(r => r.path === `/features/${f.slug}`), f.slug).toBe(true); for (const r of f.related) expect(FEATURE_SLUGS, `${f.slug} > ${r}`).toContain(r); }
  const admin = adminText.split('const PARTS')[1].split('];\n')[0]; expect([...admin.matchAll(/\['([a-z-]+)', '([^']+)', (true|false)\]/g)].map(m => [m[1], m[2], m[3]])).toEqual(FEATURES.map(f => [f.slug, f.name, String(!!f.needs)]));
});
test('every switch named here is one the app has or a part still being joined', () => {
  const known = JSON.parse(lines); const joining = ['shopHome', 'loopPassport', 'transactions', 'travel', 'watchParty'];
  for (const f of FEATURES) for (const k of f.needs?.split('|') ?? []) expect(k in known || joining.includes(k), `${f.slug}: ${k}`).toBe(true);
});
test('no price, no date, no model word, and the text for search machines says what is not open yet', () => {
  for (const f of FEATURES.filter(x => x.needs)) { const all = JSON.stringify(f); expect(all).not.toMatch(/₹|\bRs\b|\b20\d\d\b|lifetime|\bmodel\b|download size/i); }
  expect(llmsTxt('').split('\n').find(l => l.includes('(/features/lift)'))).toMatch(/step by step/); expect(shotsText + homeText).not.toContain('raji-settings');
});
