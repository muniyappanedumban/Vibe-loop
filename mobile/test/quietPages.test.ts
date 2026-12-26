// The quiet pages (features.quietPages, OFF): a print and one line on pages the app has; the page as before while the switch is off.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
test('both parts are closed by the one switch, and nothing is sent or stored', () => {
  const a = src('engines/QuietLook.tsx'); assert.equal(a.match(/useSwitch\('quietPages'\); if \(!on\) return null;/g)?.length, 2); assert.doesNotMatch(a, /call\(|AsyncStorage|fetch\(/);
});
test('on the five pages, with real numbers only; picking a stack for a post stays short', () => {
  for (const f of ['System', 'Drafts', 'Micro', 'Hub', 'Insights']) assert.match(src(`screens/${f}.tsx`), /<QuietHead who=/, f);
  assert.match(src('screens/Insights.tsx'), /big=\{num\(d\.totals\.views, 0\)\}/); assert.match(src('screens/System.tsx'), /big=\{num\(unreadNotices\(/); assert.match(src('screens/Micro.tsx'), /add \? null : <QuietHead/);
});
test('My card: the own avatar only checked, only by a tap, and marked; the day arc gives way to a festival', () => {
  const a = src('engines/MyCard.tsx'); assert.match(a, /mine\?\.allowed && !people\.mine\.stale && !people\.mine\.sets\[''\]\?\.waiting/); assert.match(a, /useState\(false\);\n\s+useEffect\(\(\) => \{ if \(!want/); assert.match(a, /MyAvatar\.mark/); assert.match(a, /disabled=\{busy \|\| \(want && !me\)\}/);
  assert.match(src('engines/DayArc.tsx'), /fest = wornFestival\(\), sky = fest \? whiteOn\(fest\) : skyOf/);
});
