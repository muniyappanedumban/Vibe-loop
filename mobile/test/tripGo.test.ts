import test from 'node:test'; import assert from 'node:assert/strict';
import { aboutTime, goUrl } from '../src/lib/tripGo.ts';
import { homeTarget } from '../src/lib/cityMap.ts';
test('a time is only about: rounded, and one figure when both ends are the same', () => {
  assert.equal(aboutTime([4, 7]), '10 min'); assert.equal(aboutTime([33, 58]), '30 min – 1 h'); assert.equal(aboutTime([72, 100]), '1 h 10 min – 1 h 40 min');
  assert.equal(aboutTime([148, 271]), '2½ h – 4½ h'); assert.equal(aboutTime([90, 90]), '1½ h');
});
test('two points make one address, about ten metres exact', () => {
  assert.equal(goUrl('glow', { lat: 11.016844, lng: 76.955833 }, { lat: 13.0827, lng: 80.2707 }), '/travel/go?side=glow&flat=11.0168&flng=76.9558&tlat=13.0827&tlng=80.2707');
  assert.deepEqual(homeTarget('go', 'glow'), { route: 'WaysToGo', params: { side: 'glow' } });
});
