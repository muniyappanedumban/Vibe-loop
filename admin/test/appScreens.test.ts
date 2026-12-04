import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { APP_SCREENS, ESSENTIAL_SCREENS } from '../src/appScreens.ts';

const routes = readFileSync(new URL('../../mobile/src/navigation/routes.ts', import.meta.url), 'utf8');
const py = readFileSync(new URL('../../backend/app/screen_rules.py', import.meta.url), 'utf8');

test('R160: the admin lists every screen of the app', () => {
  const app = new Set([...routes.matchAll(/name: '(\w+)'/g)].map(m => m[1]));
  assert.deepEqual([...app].filter(n => !APP_SCREENS.includes(n)).sort(), [], 'a new app screen: add it to admin/src/appScreens.ts');
});

test('R160: the screens that stay on are the same here and on the server', () => {
  const server = new Set([...(py.match(/ESSENTIAL = frozenset\(\{([^}]*)\}/)?.[1] ?? '').matchAll(/'(\w+)'/g)].map(m => m[1]));
  assert.deepEqual([...server].sort(), [...ESSENTIAL_SCREENS].sort());
  const never = routes.length && readFileSync(new URL('../../mobile/src/lib/sectionSwitches.ts', import.meta.url), 'utf8');
  for (const n of (never.match(/NEVER_SWITCHED = \[([^\]]*)\]/)?.[1] ?? '').match(/\w+/g) ?? []) assert.ok(ESSENTIAL_SCREENS.includes(n), n);
});
