// Owner's points on the admin panel, 15 Dec: menu drawings, grouped switches, no code names on the page, RAJI tabs and switches, billing under a person.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { SWITCH_GROUPS, switchGroup } from '../src/easyAdmin';
const read = (p: string) => readFileSync(new URL('../src/' + p, import.meta.url), 'utf8');

test('every menu page has its own meaning in the drawings, never the fallback star', () => {
  const icons = read('icons.tsx'); const drawn = new Set([...icons.matchAll(/^ {2}'?([\w-]+)'?: '/gm)].map(m => m[1]));
  const alias = Object.fromEntries([...icons.slice(icons.indexOf('PAGE_ICON')).split('\n')[0].matchAll(/(\w+): '([\w-]+)'/g)].map(m => [m[1], m[2]]));
  for (const v of Object.values(alias)) assert.ok(drawn.has(v), v);
  const app = read('App.tsx'); const from = app.indexOf('export const PAGES'); const pages = [...app.slice(from, app.indexOf('\n]', from)).matchAll(/^ {2}\['([a-zA-Z0-9]+)', ['"]/gm)].map(m => m[1]);
  assert.ok(pages.length > 100); assert.deepEqual(pages.filter(p => !drawn.has(p) && !alias[p]), []);
});
test('a switch is in one group', () => {
  assert.deepEqual(['rjiChat', 'rajiPets', 'bizAway', 'adZones', 'callHold', 'chatUpi', 'addons.hush.x'].map(k => switchGroup(k, k.startsWith('addons') ? 'hush' : null)), ['raji', 'raji', 'business', 'business', 'hush', 'hush', 'hush']);
  assert.equal(switchGroup('storyVideo', 'glow'), 'glow'); assert.equal(switchGroup('addFriends'), 'shared'); assert.equal(SWITCH_GROUPS.length, 9); assert.equal(switchGroup('landingStories'), 'website'); assert.equal(switchGroup('mapCrowds'), 'map'); assert.equal(switchGroup('readLater'), 'links');      // vl9 22 Dec: Websites, VibeMap, Links
});
test('no code name is printed under a switch', () => { for (const p of ['App.tsx', 'pages/UserAppSettings.tsx']) assert.doesNotMatch(read(p), /className="easykey"/); });
test('RAJI: every tab is in exactly one group, and a switch there needs a reason', () => {
  const s = read('pages/RjiAi.tsx'); const list = (x: string) => [...x.matchAll(/'([^']+)'/g)].map(m => m[1]);
  const tabs = list(s.match(/const TABS = \[(.*?)\] as const/)![1]); const groups = [...s.match(/TAB_GROUPS: .*? = (\[\[.*\]\]);/)![1].matchAll(/\['[^']+', \[(.*?)\]\]/g)].flatMap(m => list(m[1]));
  assert.deepEqual([...groups].sort(), [...tabs].sort()); assert.match(s, /why\.trim\(\)\.length < 5\) \{ setMsg/);
});
test('billing sits in the person panel and opens only when asked, for finance staff', () => {
  const a = read('App.tsx'); const b = a.slice(a.indexOf('function MemberBilling'), a.indexOf('function MemberDrawer'));
  assert.match(b, /finance\.read/); assert.match(b, /open \? <Bills/); assert.match(a, /<MemberBilling key=/);
});
