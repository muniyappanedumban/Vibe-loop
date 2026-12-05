// Places screens (vibeloop7's admin screen sweep): closed unless the admin turned their server switch on.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { sectionOn } from '../src/lib/sectionSwitches';

const NEED: Record<string, Record<string, boolean>> = {
  TravelList: { travel: true, travelList: true }, Trips: { travel: true, travelTrips: true }, Trip: { travel: true, travelTrips: true },
  OneTap: { oneTap: true }, WorthItCompare: { worthit: true }, WorthItEdit: { worthit: true },
};
test('places screens are closed unless their switches are on', () => {
  for (const [r, on] of Object.entries(NEED)) {
    assert.equal(sectionOn(r, undefined), false, r); assert.equal(sectionOn(r, {}), false, r); assert.equal(sectionOn(r, on), true, r);
  }
  assert.equal(sectionOn('TravelList', { travelList: true }), false);   // the travel section itself must be on too
  assert.equal(sectionOn('Notes', {}), true);   // 'Notes' is the released personal notes screen, never a travel one
});
