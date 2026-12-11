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
test('ProductView: accent price and divider reviews while ON, today\'s look while OFF', () => {
  const hub = readFileSync('src/screens/Hub.tsx', 'utf8');
  const body = hub.slice(hub.indexOf('export function ProductView('));
  assert.ok(body.indexOf("const skyP = useSkyline('glow')") < body.indexOf('if (!storeOn) return'));
  assert.match(body, /skyP \? \[T\.h1, \{ color: skyP\.c\.accent/);
  assert.match(body, /: \{ marginBottom: 8 \}\}>/);
});
test('Earn dashboard: tab pills while ON, segmented control while OFF', () => {
  const e = readFileSync('src/screens/Earn.tsx', 'utf8');
  assert.match(e, /const sky = useSkyline\('glow'\)/);
  assert.match(e, /sky \? <SkylinePills [\s\S]*?: <Segmented /);
});
test('SupportTicket: chat bubbles while ON, today\'s cards while OFF', () => {
  const s = readFileSync('src/screens/SupportTickets.tsx', 'utf8');
  const body = s.slice(s.indexOf('export function SupportTicket('));
  assert.match(body, /const sky = useSkyline\('glow'\)/);
  assert.match(body, /style=\{sky \? \{[^}]*alignSelf: m\.from === 'staff'[^}]*\} : \{ marginBottom: 6, backgroundColor: m\.from === 'staff' \? C\.violetSoft : C\.surface \}\}/);
});
test('CreatorPlanner: format pills while ON, chips while OFF', () => {
  const s = readFileSync('src/screens/CreatorLearn.tsx', 'utf8');
  const body = s.slice(s.indexOf('export function CreatorPlanner('));
  assert.match(body, /const sky = useSkyline\('glow'\)/);
  assert.match(body, /sky \? <SkylinePills [\s\S]*?: <View style=\{wrap\}>\{fm\.d\.proven\.map/);
});
test('ProductView reviews: star icons while ON, text stars while OFF', () => {
  const hub = readFileSync('src/screens/Hub.tsx', 'utf8');
  const body = hub.slice(hub.indexOf('export function ProductView('));
  assert.match(body, /skyP \? <View [^>]*>\{\[1, 2, 3, 4, 5\]\.map\(n => <Icon key=\{n\} name="star"/);
  assert.match(body, /: <Text style=\{\{ fontWeight: '700', color: C\.ink \}\}>\{'★'\.repeat\(x\.rating\)\}/);
});
