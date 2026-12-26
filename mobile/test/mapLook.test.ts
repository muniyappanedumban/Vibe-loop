// The map in the LoopVib look (loopLook): every tool of the page before is still drawn, once per look, and the old page stands when the switch is off.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import * as fs from 'node:fs';
const read = (f: string) => String(fs.readFileSync(new URL('../src/' + f, import.meta.url), 'utf8'));
test('the city map draws its tools in both looks, never twice in one', () => {
  const s = read('screens/CityMap.tsx'); assert.match(s, /const look = useMapLook\(\)/);
  assert.equal(s.split('{tools}').length - 1, 2); assert.match(s, /\{look && info\.cities\.length \? <View[^>]*>\{tools\}/); assert.match(s, /: <View[^>]*>\{tools\}\{layerChips\}/);
  for (const part of ['<MapMark', '<MapPin', '<MapMore', "icon={'target' as any}"]) assert.ok(s.includes(part), part);
});
test('who sees me: from the running shares, one or all can be ended', () => {
  const s = read('components/MapMore.tsx'), l = read('chat/LiveLocation.tsx'); assert.match(s, /onPress=\{\(\) => end\(\)\}/); assert.match(s, /onPress=\{\(\) => end\(l\.id\)\}/);
  assert.match(l, /'\/me\/live-location\/stop'\); await load\(\)/); assert.match(l, /list: running\(d\.sharing, Date\.now\(\)\)/);
});
test('stops on a way: only while the server lists them, no more than it takes, and the way is asked again', () => {
  const r = read('components/MapRoute.tsx'); assert.match(r, /\{stopsOn \? <>/); assert.match(r, /MOST_STOPS = 8/); assert.match(r, /to\.lng, via\]\)/); assert.match(read('screens/CityMap.tsx'), /stopsOn=\{info\.stops === true\}/);
});
