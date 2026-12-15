import { test } from 'node:test'; import assert from 'node:assert/strict'; import { grouped } from '../src/navGroups.ts'; import { modesOf, skylineMode } from '../src/skyline.ts';
test('every page is shown once, in its group; an unknown one is not lost; an empty group is not drawn', () => {
  const g = grouped([['/', 'Overview'], ['/billing', 'Billing'], ['/campaigns', 'Campaigns'], ['/new-page', 'New']]);
  assert.deepEqual(g.map(x => x[0]), ['', 'Ads', 'Money', 'Your business']); assert.deepEqual(g.flatMap(x => x[1].map(i => i[0])), ['/', '/campaigns', '/billing', '/new-page']);
});
test('a person’s own look is used only where the server allows it', () => {
  const cfg = { features: { skyline: true }, appearance: { modes: { social: ['light', 'dark'] } } };
  assert.equal(skylineMode(cfg, 'dark'), 'dark'); assert.equal(skylineMode(cfg, 'glass'), 'auto'); assert.equal(skylineMode({}, 'dark'), null); assert.deepEqual(modesOf(cfg), ['light', 'dark']);
});
