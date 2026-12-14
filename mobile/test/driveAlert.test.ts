import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { ahead, bearing, parked, alertLine, kmhOf, metres, needPoints, nextAlert, reach, tooFast, AGAIN_MS } from '../src/lib/driveAlert';

const cam = { id: 'c1', name: 'Camera', kind: 'speed_camera', lat: 9.9700, lng: 76.2400 }, toll = { id: 't1', name: 'Toll', kind: 'toll', lat: 9.9760, lng: 76.2400 };
test('drive alerts: the nearest marked point inside the reach, told once in ten minutes', () => {
  const at = { lat: 9.9680, lng: 76.2400, kmh: 40 };                    // about 220 m south of the camera
  assert.ok(Math.abs(metres(at, cam) - 223) < 5); assert.equal(reach(40), 250); assert.equal(reach(100), 556); assert.equal(reach(200), 800); assert.equal(reach(null), 250);
  const a = nextAlert(at, [toll, cam], {}, 1_000_000)!; assert.equal(a.p.id, 'c1'); assert.equal(alertLine(a.p, a.m), 'Speed camera in about 200 metres');
  assert.equal(nextAlert(at, [toll, cam], { c1: 1_000_000 }, 1_000_000 + AGAIN_MS - 1), null);      // not again at once; the toll is too far
  assert.equal(nextAlert(at, [cam], { c1: 1_000_000 }, 1_000_000 + AGAIN_MS)!.p.id, 'c1');
  assert.equal(alertLine({ ...cam, kind: 'odd' }, 20), 'Road alert in about 50 metres');
  assert.equal(alertLine(cam, 200, k => k === 'ahead' ? '{n} m: {what}' : 'CAM'), '200 m: CAM');
});
test('drive alerts: the speed is the person\u2019s own limit, and points are asked for again only after 2 km', () => {
  assert.equal(kmhOf(16.7), 60); assert.equal(kmhOf(-1), null); assert.equal(kmhOf(undefined), null);
  assert.equal(tooFast(63, 60), false); assert.equal(tooFast(64, 60), true); assert.equal(tooFast(null, 60), false); assert.equal(tooFast(90, null), false);
  const at = { lat: 9.968, lng: 76.24, kmh: 50 }; assert.equal(needPoints(at, null), true); assert.equal(needPoints(at, { lat: 9.97, lng: 76.24 }), false); assert.equal(needPoints(at, { lat: 9.99, lng: 76.24 }), true);
});
test('drive alerts: started by a tap, foreground only, stopped on leaving, nothing kept', () => {
  const s = readFileSync(new URL('../src/screens/DriveAlerts.tsx', import.meta.url), 'utf8');
  assert.doesNotMatch(s, /Background|AsyncStorage|startLocationUpdates|TaskManager/); assert.match(s, /return \(\) => \{ here\.current = false; sub\.current\?\.remove\(\); sub\.current = null; stayAwake\(false\); \}; \}, \[open\]\)/);
  assert.ok(s.indexOf('watchPositionAsync') > s.indexOf('const start = async')); assert.doesNotMatch(s, /useEffect\([^)]*start\(/); assert.match(s, /toFixed\(3\)/);
  assert.match(readFileSync(new URL('../src/lib/sectionSwitches.ts', import.meta.url), 'utf8'), /DriveAlerts: 'travelDriveAlerts'/);
});

test('leaving the page always lets go of the place, also while the phone is still asking', () => {
  const page = readFileSync(new URL('../src/screens/DriveAlerts.tsx', import.meta.url), 'utf8');
  assert.match(page, /if \(!here\.current\) \{ w\.remove\(\); return; \}/); assert.match(page, /if \(!open\) stop\(\)/);
});

test('drive alerts: silent while parked, and nothing about a point already passed', () => {
  const at = { lat: 9.9680, lng: 76.2400, kmh: 40 };
  assert.equal(parked(0), true); assert.equal(parked(4), true); assert.equal(parked(5), false); assert.equal(parked(null), false);
  assert.equal(nextAlert({ ...at, kmh: 0 }, [cam], {}, 1_000_000), null); assert.ok(nextAlert({ ...at, kmh: null }, [cam], {}, 1_000_000));
  assert.ok(Math.abs(bearing(at, cam)) < 1); assert.equal(ahead({ ...at, dir: 10 }, cam), true); assert.equal(ahead({ ...at, dir: 350 }, cam), true); assert.equal(ahead({ ...at, dir: 180 }, cam), false);
  assert.equal(nextAlert({ ...at, dir: 180 }, [cam], {}, 1_000_000), null); assert.ok(nextAlert({ ...at, dir: -1 }, [cam], {}, 1_000_000), 'direction unknown: told');
  const s = readFileSync(new URL('../src/screens/DriveAlerts.tsx', import.meta.url), 'utf8'); assert.match(s, /PARKED_MS\) \{ stop\(\)/); assert.ok(s.indexOf('stayAwake(true)') > s.indexOf('sub.current = w'));
});
