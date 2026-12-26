import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { landing, routeFor } from '../src/lib/pushOpen.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (f: string) => __RFS(new URL('../' + f, import.meta.url), 'utf8');
test('a Hush tab opens on the Hush side whoever sent the notice; a profile with an id is that person', () => {
  const names = ['Main', 'ChatMain', 'CreatorProfile', 'Notifications'];
  assert.deepEqual(landing('Towns', names), { tab: 'chat', screen: 'Towns' });
  assert.deepEqual(landing('Profile', names, { id: 'u2' }), { screen: 'CreatorProfile' });
  assert.deepEqual(landing('Profile', names), { tab: 'social', screen: 'Profile' });
});
test('every page a server notice names is a page of the app', () => {
  const app = src('App.tsx') + readdirSync(new URL('../src/screens/extras/', import.meta.url)).map(f => src('src/screens/extras/' + f)).join('') +   /* the add-on pages */ src('src/components/ModuleSwitch.tsx'); const dir = new URL('../../backend/app/', import.meta.url); const bad: string[] = [];
  for (const f of readdirSync(dir).filter(x => x.endsWith('.py'))) for (const line of __RFS(new URL(f, dir), 'utf8').split('\n')) {
    if (!/Notice\(|notice\(|notify\(|activity\(|queue\(/.test(line)) continue;
    for (const m of line.matchAll(/(?:\broute=|"route": )"([A-Z]\w+)"/g)) if (!new RegExp(`\\b${routeFor(m[1])}\\b`).test(app)) bad.push(`${f}: ${m[1]}`);
  }
  assert.deepEqual([...new Set(bad)], []);
});
test('the notices lists and push taps land the same way', () => {
  for (const f of ['src/screens/System.tsx', 'src/screens/CreatorHub.tsx']) assert.match(src(f), /openNotice\(navigation, n as any\)/);
  assert.match(src('src/lib/push.ts'), /landing\(r, .*, p\)/);
});
test('settings: sign out is last, and support has no topic chosen', () => {
  const s = src('src/screens/Extras.tsx'); assert.match(s, /<SignOutButton navigation=\{navigation\} \/>\n    <\/Screen>/);
  const c = src('src/screens/SupportTickets.tsx'); assert.match(c, /\[cat, setCat\] = useState\((''|given)\)/); assert.ok(c.indexOf('"What happened?"') < c.indexOf('topics.map'));
});
