// R62 Creator Growth rules.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { windowReached, visibleSections, splitShare, short, GROWTH_SECTIONS, sameAge, more } from '../src/lib/creatorGrowth.ts';
test('sections: master features.<key> AND defaults.<mode>.sections.<key>, both exactly true (vibeloop5)', () => {
  const on = (keys: string[], mode = 'glow') => ({ features: Object.fromEntries(keys.map(k => [k, true])), defaults: { [mode]: { sections: Object.fromEntries(keys.map(k => [k, true])) } } });
  assert.deepEqual(visibleSections({}, 'glow'), []); assert.deepEqual(visibleSections(on(['creatorAnalytics']), 'glow'), []);
  assert.deepEqual(visibleSections(on(['creatorGrowth', 'creatorAnalytics']), 'glow').map(s => s.key), ['creatorAnalytics']);
  assert.deepEqual(visibleSections(on(['creatorGrowth', 'creatorAnalytics']), 'hush'), []);
  assert.equal(GROWTH_SECTIONS.length, 7);
});
test('windows report "not yet" until they pass', () => { const t = Date.UTC(2026, 11, 2); assert.equal(windowReached(t, '1h', t + 30 * 60e3), false); assert.equal(windowReached(t, '1h', t + 60 * 60e3), true); });
test('organic and paid apart; numbers in Indian style', () => { assert.deepEqual(splitShare(790, 30), { organic: 790, paid: 30, organicPct: 96, paidPct: 4 }); assert.deepEqual(splitShare(0, 0).organicPct, 0); assert.equal(short(1240), '1,240'); assert.equal(short(125000), '1.3 L'); });
test('privacy: "fewer than 5" shown as given, never 0', async () => { const { showCount } = await import('../src/lib/creatorGrowth.ts'); assert.equal(showCount('fewer than 5'), 'fewer than 5'); assert.equal(showCount(0), '0'); assert.equal(showCount(null), '—'); });
test('analytics screen follows d17f5942: sources and states shown, no age bands, no per-window shares', async () => { const fs = await import('node:fs'); const s = __RFS(new URL('../src/screens/CreatorGrowth.tsx', import.meta.url), 'utf8'); assert.match(s, /\/posts\/\$\{encodeURIComponent\(pid\)\}\/insights/); assert.match(s, /Where views came from/); assert.doesNotMatch(s, /age/i.source ? /ageBand|age group/i : /x^/); assert.match(s, /Shares aren't counted per window/); });
// vibeloop2 6c519c52 privacy contract: no watch time/impressions/score/"other" state; band shown; 429 → "ask again later".
import { test as t2 } from 'node:test'; import a2 from 'node:assert/strict'; import fs2 from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
t2('privacy contract 6c519c52', () => {
  const s = fs2.readFileSync(new URL('../src/screens/CreatorGrowth.tsx', import.meta.url), 'utf8');
  for (const gone of ['avgWatchSec', 'impressions', 'q.score', "'other' ? 'Other states'"]) a2.ok(!s.includes(gone), gone);
  a2.match(s, /q\.band/); a2.match(s, /429 \? 'You can ask again later'/);
});
t2('guide detail reads /learn/guides/{slug}?module= (vibeloop5 b9e74fe1)', () => {
  a2.match(fs2.readFileSync(new URL('../src/screens/Hub.tsx', import.meta.url), 'utf8'), /\/learn\/guides\/\$\{encodeURIComponent\(slug\)\}\?module=/);
  a2.match(fs2.readFileSync(new URL('../src/screens/CreatorGrowth.tsx', import.meta.url), 'utf8'), /slug: i\.slug, module: mode/);
});
t2('guide sections use the server keys (vibeloop5 b9e74fe1: learningCentre|videoGuide|captionGuide|algorithmGuide|adsGuide); Hush has its own entry', async () => {
  const { GROWTH_SECTIONS } = await import('../src/lib/creatorGrowth.ts');
  for (const s of GROWTH_SECTIONS) if (s.route === 'GuideList') a2.equal((s.params as any).section, s.key);
  a2.match(fs2.readFileSync(new URL('../src/chat/screens/HushSettings.tsx', import.meta.url), 'utf8'), /'hush'\)\.length > 0[\s\S]*navigate\('CreatorGrowth', \{ mode: 'hush' \}\)/);
});

test('two posts are compared at the latest age both have reached, and a hidden count never wins', () => {
  const r = (...on: string[]) => ['15m', '1h', '24h', '7d'].map(label => ({ label, reached: on.includes(label) })) as any;
  assert.equal(sameAge(r('15m', '1h', '24h', '7d'), r('15m', '1h')), '1h'); assert.equal(sameAge(r('15m'), r()), null);
  assert.deepEqual([more(10, 5), more(5, 10), more(5, 5), more('fewer than 5', 10), more(undefined, 10)], ['a', 'b', null, null, null]);
});
