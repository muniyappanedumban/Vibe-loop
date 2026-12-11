import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const sys = readFileSync('src/screens/System.tsx', 'utf8');
const pills = readFileSync('src/components/SkylinePills.tsx', 'utf8');
test('Activity: Skyline hook in Notifications, OFF keeps chips and cards', () => {
  const body = sys.slice(sys.indexOf('export function Notifications('));
  assert.match(body, /const sky = useSkyline\('glow'\)/);
  assert.match(body, /sky \? <SkylinePills[\s\S]*?: <View style=\{\{ flexDirection: 'row'[\s\S]*?<Chip /);
  assert.equal((body.match(/\.\.\.\(sky \? \[skyRow\(/g) || []).length, 2);
});
test('SkylinePills: colours from tokens only, no hex', () => {
  assert.doesNotMatch(pills, /#[0-9a-fA-F]{3,8}\b/);
});
test('SpeakUp: category pills while ON, chips while OFF', () => {
  const hub = readFileSync('src/screens/Hub.tsx', 'utf8');
  const body = hub.slice(hub.indexOf('export function SpeakUp('), hub.indexOf('export function', hub.indexOf('export function SpeakUp(') + 10));
  assert.match(body, /const sky = useSkyline\('glow'\)/);
  assert.match(body, /sky \? <View[^>]*><SkylinePills [\s\S]*?: <View[^>]*>\{cats\.map/);
});
