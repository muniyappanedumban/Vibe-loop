// A fault on one page stays on that page: the tabs and the other pages go on (package safe.tsx, 27 Dec).
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const src = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
test('every page has the guard outside its lock, so Try again asks for the lock once more', () => {
  const g = src('src/components/Gate.tsx'); assert.match(g, /<PageGuard name=\{key\}[^>]*><PlainPage name=\{key\} \/><HushLock/); assert.match(g, /<\/HushLock><\/PageGuard>/);
});
test('every tab has it, made once outside the navigator', () => {
  const a = src('App.tsx'); assert.match(a, /^const GLOW_PAGES = guardTabs\(SOCIAL_TABS\), HUSH_PAGES = guardTabs\(CHAT_TABS\);/m);
  assert.match(a, /component=\{GLOW_PAGES\[i\.key\]\}/); assert.match(a, /component=\{HUSH_PAGES\[i\.key\]\}/); assert.doesNotMatch(a, /component=\{(SOCIAL|CHAT)_TABS\[/);
});
test('the fault is reported with the page name only; the guard around the whole app stays and reports too', () => {
  const p = src('src/components/PageGuard.tsx'); assert.match(p, /report\(err, false, this\.props\.name\)/); assert.doesNotMatch(p, /route\?\.params|props\.params/);
  assert.match(src('App.tsx'), /<AppErrorBoundary>/); assert.match(src('src/components/SystemStates.tsx'), /report\(err, false, 'app'\)/);
});
