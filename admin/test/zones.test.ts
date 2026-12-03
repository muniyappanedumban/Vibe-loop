import { test } from 'node:test';
import assert from 'node:assert/strict';
import { PLACE, stateZone, zoneWarnings, type Zones } from '../src/zones.ts';

test('every state has its own place on the map', () => {
  assert.equal(Object.keys(PLACE).length, 36); assert.equal(new Set(Object.values(PLACE).map(String)).size, 36);
});

test('the higher zone wins, and overlaps are said', () => {
  const z: Zones = [['A', { name: 'A', countries: [], states: ['TN', 'TS'], pins: ['641002'] }], ['B', { name: 'B', countries: [], states: ['TN', 'TG'], pins: ['641002'], districts: ['TN:salem'] }],
    ['C', { name: 'C', countries: [], districts: ['salem'] }], ['IN', { name: 'India', countries: ['IN'] }]];
  assert.deepEqual(stateZone(z, 'TG'), { key: 'A', listed: true }); assert.deepEqual(stateZone(z, 'KA'), { key: 'IN', listed: false });
  const w = zoneWarnings(z, { TN: 'Tamil Nadu' });
  assert.equal(w.length, 3); assert.match(w[0], /TG, Tamil Nadu|Tamil Nadu, TG/); assert.match(w[1], /641002/); assert.match(w[2], /salem: in B and C/i);
  assert.deepEqual(zoneWarnings([z[0], z[3]]), []);
  assert.deepEqual(zoneWarnings([['X', { name: 'X', countries: [], districts: ['TN:x'] }], ['Y', { name: 'Y', countries: [], districts: ['KA:x'] }], z[3]]), []);      // two districts with one name
});

test('what reaches nobody, and what a zone takes without being asked', () => {
  const w = zoneWarnings([['S', { name: 'South', countries: ['IN'], states: ['TN'] }], ['E', { name: 'Empty', countries: [] }], ['F', { name: 'Far', countries: ['LK'], states: ['KA'] }]]);
  assert.equal(w.length, 3); assert.match(w[0], /covers nothing/); assert.match(w[1], /not India/); assert.match(w[2], /also get S/);
});
