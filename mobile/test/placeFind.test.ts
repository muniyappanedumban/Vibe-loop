import test from 'node:test';
import assert from 'node:assert/strict';
import { askUrl, foundLine, hasCard, hit, inTab, isAsk, searchUrl, type Found } from '../src/lib/placeFind.ts';
const f: Found = { id: 's1', name: 'Cross Cut Road', kind: 'street', what: 'Street', where: 'Gandhipuram, Coimbatore', lat: 11, lng: 77, km: 1.24 };
test('a place is said in words, never in numbers of a position', () => { assert.equal(foundLine(f), 'Street · Gandhipuram, Coimbatore · 1.2 km'); assert.equal(foundLine({ ...f, km: 0.31, where: '' }), 'Street · 300 m'); assert.equal(foundLine({ ...f, km: 91.3 }), 'Street · Gandhipuram, Coimbatore · 91 km'); });
test('the typed start is bold', () => { assert.deepEqual(hit('Cross Cut Road', ' cross cut'), ['Cross Cut', ' Road']); assert.deepEqual(hit('DB Road', 'cross'), ['', 'DB Road']); });
test('a question and a name', () => { assert.ok(isAsk('medical shop near Cross Cut Road') && isAsk('food near me')); assert.ok(!isAsk('Cross Cut Road') && !isAsk('near')); });
test('tabs, addresses and cards', () => { assert.ok(inTab(f, 'all') && inTab(f, 'street') && !inTab(f, 'place') && !inTab({ ...f, kind: 'area' }, 'place')); assert.ok(hasCard(f) && !hasCard({ ...f, id: 'pin:641012' }));
  assert.equal(searchUrl('glow', ' a&b ', null), '/travel/search?side=glow&q=a%26b'); assert.equal(askUrl('hush', 'x y', { lat: 11.01712, lng: 76.9 }), '/travel/ask?side=hush&q=x%20y&lat=11.017&lng=76.900'); });
