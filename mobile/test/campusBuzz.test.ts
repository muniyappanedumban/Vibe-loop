import { test } from 'node:test';
import assert from 'node:assert/strict';
import { onCampusDomain, campusPath, campusPlace } from '../src/lib/campusBuzz';

test('domain check', () => {
  assert.equal(onCampusDomain(' A@Kit.ac.in ', ['kit.ac.in']), true);
  assert.equal(onCampusDomain('a@sub.kit.ac.in', ['kit.ac.in']), false);
  assert.equal(onCampusDomain('kit.ac.in', ['kit.ac.in']), false);
});
test('path and place', () => {
  assert.equal(campusPath('  '), '/campus/colleges');
  assert.equal(campusPath('iit b'), '/campus/colleges?q=iit%20b');
  assert.equal(campusPlace({ city: 'Pune', state: '' }), 'Pune');
});
