// Speed and calm (owner 27 Dec): the app does not ask the whole /bootstrap again on every return to it.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const app = readFileSync(new URL('../App.tsx', import.meta.url), 'utf8');
test('a return to the app refreshes only when the last sync is older than 15 s', () => {
  assert.match(app, /if \(s === 'active'\) \{ loadConfig\(\); if \(Date\.now\(\) - \(useSession\.getState\(\)\.lastSync \?\? 0\) > 15_000\) refresh\(\); \}/);
});
test('/pulse has one asker: the root timer stands back while the Hush tabs ask', () => {
  assert.match(app, /hushPulses = true; const t = setInterval/); assert.match(app, /return \(\) => \{ clearInterval\(t\); hushPulses = false; \}/);
  assert.match(app, /AppState\.currentState !== 'background' && !hushPulses\) chat\.pulse\(\)/);
});
test('Home asks the week\'s views only for somebody who has posted', () => {
  const s = readFileSync(new URL('../src/screens/Social.tsx', import.meta.url), 'utf8');
  assert.match(s, /const posted = st\.posts\.some\(p => p\.by === 'me'\);/); assert.match(s, /if \(online\(\) && !simple && posted\) apiCall<any>\('GET', '\/me\/creator\/analytics\?days=7'\)/);
});
test('my profile draws the grid 12 at a time with Show more', () => {
  const s = readFileSync(new URL('../src/screens/Money.tsx', import.meta.url), 'utf8');
  assert.match(s, /grid\.slice\(0, shown\)\.map/); assert.match(s, /grid\.length > shown \? <Btn small kind="ghost" title=\{\$t\('app\.next\.more', 'Show more'\)\} onPress=\{\(\) => setShown\(n => n \+ 12\)\}/);
});
test('a change shown at once that the server refused is said at the top, not only put back quietly', () => {
  const s = readFileSync(new URL('../src/lib/sync.ts', import.meta.url), 'utf8');
  assert.ok(s.includes("useSession.setState({ error: e.message }); try { require('./flash').flash($t('app.sync.not_saved', 'Not saved. It is back as it was.'), 'err'); } catch { /* no toast host yet */ } refresh();"));
});
