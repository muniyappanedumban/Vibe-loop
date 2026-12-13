// What the admin switches off is not offered anywhere: the tools a person sees, the help pages of a side.
import test from 'node:test';
import assert from 'node:assert/strict';
import { homeFrom, toolsFrom } from '../src/lib/simplePlaces';
import { pageSideOpen, setSides } from '../src/lib/sides';

const routes = (features: any) => toolsFrom({ features, simple: { tools: ['ads', 'rji', 'shop', 'nope'], home: 'ads' } }).map(x => x.route);
test('Ads Manager and RAJI are placed tools only while their main switch is on, also when money and ads are on', () => {
  assert.deepEqual(routes({ adsManagerApp: true, rji: true, money: true, ads: true }).slice(0, 2), ['Business', 'RjiAi']);
  const off = routes({ adsManagerApp: false, rji: false, money: true, ads: true }); assert.ok(!off.includes('Business') && !off.includes('RjiAi'));
  assert.equal(homeFrom({ features: { adsManagerApp: false, money: true, ads: true }, simple: { home: 'ads' } }), null);
  assert.equal(homeFrom({ features: { adsManagerApp: true }, simple: { home: 'ads' } })?.route, 'Business');
});
test('a help page about one side goes with that side', () => {
  try {
    setSides({ social: true, chat: false }); assert.deepEqual(['glow', 'hush', 'both', undefined].map(pageSideOpen as any), [true, false, true, true]);
    setSides({ social: false, chat: true }); assert.deepEqual(['glow', 'hush', 'both'].map(pageSideOpen as any), [false, true, true]);
  } finally { setSides(undefined); }
});
