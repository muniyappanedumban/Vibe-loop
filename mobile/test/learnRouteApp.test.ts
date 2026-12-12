// R186 Learn Route in the app: only links the server returned are shown; the listing path keeps its filters.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { actions, listingsPath } from '../src/learn/learnRouteModel.ts';

const base = { id: 'lr_1', category: 'coaching', kind: 'physical' as const, name: 'Hall', summary: '', price: 'free' as const, languages: [] };

test('no link from the server, no button', () => assert.deepEqual(actions(base), []));
test('the server\'s links, in order: navigate, app, then course', () => {
  assert.deepEqual(actions({ ...base, open: 'https://x.in/c', appLink: 'app://c', navigate: 'https://maps.example/x' }).map(a => a.kind), ['navigate', 'app', 'open']);
});
test('the listings path carries category, search and price', () => {
  assert.equal(listingsPath('coaching', '  python ', 'free'), '/learn-route/listings?category=coaching&q=python&price=free');
  assert.equal(listingsPath('coaching', '', ''), '/learn-route/listings?category=coaching');
});
test('never a script, a file, an intent or one of our own screens, and only https pages', () => {
  for (const appLink of ['javascript://x', 'intent://x', 'file://x', 'vibeloop://open/Payout']) assert.deepEqual(actions({ ...base, appLink }), []);
  assert.deepEqual(actions({ ...base, open: 'http://x.in', navigate: 'javascript:alert(1)' }), []);
});
