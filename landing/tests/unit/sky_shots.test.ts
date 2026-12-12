// R190: the website shows the Skyline phone pictures only while its Skyline design is on, and only where one exists.
import { describe, it, expect } from 'vitest';
import { skyShot } from '../../src/lib/skyShots';

describe('skyShot', () => {
  it('keeps every picture while Skyline is off', () => {
    expect(skyShot('/screens/drift.jpg', false)).toBe('/screens/drift.jpg');
  });
  it('swaps a picture that has a Skyline version', () => {
    expect(skyShot('/screens/drift.jpg', true)).toBe('/screens/skyline/drift.jpg');
  });
  it('keeps a picture with no Skyline version, and anything outside /screens', () => {
    expect(skyShot('/screens/new-loop.jpg', true)).toBe('/screens/new-loop.jpg');
    expect(skyShot('/brands/nexa-ride.png', true)).toBe('/brands/nexa-ride.png');
  });
});
