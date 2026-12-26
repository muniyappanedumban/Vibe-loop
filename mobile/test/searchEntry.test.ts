// R187 §3: a way into search from Home, Drift (Explore), Flicks, Stories and a profile, shown only while unifiedSearch is on.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
test('nothing at all while unifiedSearch is off', () => {
  const s = src('components/SearchEntry.tsx');
  assert.match(s, /unifiedSearch === true/); assert.match(s, /if \(!on\) return null;/); assert.match(s, /openSearch\(navigation, from, who\)/);
});
test('each place opens search from where it is', () => {
  const social = src('screens/Social.tsx');
  for (const f of ['home', 'flicks', 'stories']) assert.match(social, new RegExp(`<SearchEntry navigation=\\{navigation\\} from="${f}"`));
  assert.match(src('screens/Discover.tsx'), /<SearchEntry navigation=\{navigation\} from="explore"/);
  assert.match(src('screens/Hub.tsx'), /<SearchEntry navigation=\{navigation\} from="profile" who=\{\{ id: srv\?\.user\?\.id \?\? id, name: shown\.name \}\}/);
});
test('the existing search bar opens the older page while unifiedSearch is off, the one search while it is on (S20.7)', () => {
  assert.match(src('screens/Discover.tsx'), /navigation\.navigate\(find\)/); assert.match(src('screens/Discover.tsx'), /find = useSearchRoute\(\)/);
  assert.match(src('lib/searchPage.ts'), /unifiedSearch === true \? 'SearchAll' : 'Search'\)/);
});
