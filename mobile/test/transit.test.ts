import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { hasLines, lineTitle, lineUrl, linesUrl, timesLine } from '../src/lib/transit.ts';
test('lines: names and addresses', () => {
  assert.equal(lineTitle({ ref: '7', name: 'Stand to Beach' }), '7 · Stand to Beach'); assert.equal(lineTitle({ ref: 'M1', name: 'Line M1' }), 'Line M1'); assert.equal(lineTitle({ ref: '', name: 'Blue' }), 'Blue');
  assert.equal(linesUrl('glow', 'travelBus', { lat: 9.96712, lng: 76.24 }), '/travel/lines?side=glow&layer=travelBus&lat=9.967&lng=76.240'); assert.equal(lineUrl('hush', { set: 'testpur', id: '1' }), '/travel/lines/testpur/1?side=hush');
  assert.ok(hasLines('travelMetro') && !hasLines('travelFlights') && !hasLines('places')); assert.equal(timesLine([0, 4, 12], 'now'), 'now, 4 min, 12 min');
});
test('metro, bus and flight are for looking only: no link, no price and no booking in this part of the map', () => {
  const s = readFileSync(new URL('../src/components/TransitLines.tsx', import.meta.url), 'utf8');
  assert.ok(!/openLinkSafely|Linking|openURL|https?:|book(?!ing, no price)|₹|rupees|navigate/i.test(s.split('\n').slice(3).join('\n')));
});
