// A person's own change that the server refused must be said: these four looked done and weren't.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = (f: string) => readFileSync(`src/${f}`, 'utf8');
test('clearing searches, rating help, the feed dial and unmuting a Mood say when they fail', () => {
  for (const [f, path] of [['screens/Connect.tsx', "call('DELETE', `/me/search-history"], ['screens/Hub.tsx', "/rate`, { stars: n }"], ['components/Signature.tsx', "call('PUT', '/me/feed-dial'"], ['chat/screens/HushSettings.tsx', "call('DELETE', `/me/mood-mutes/"]]) {
    const s = src(f), i = s.indexOf(path); assert.ok(i > 0, path);
    assert.match(s.slice(i, i + 420).split('.catch(')[1], /^\(?e(: any)?\)? => (\{ setD|setHistErr|show)/, path);
  }
});
