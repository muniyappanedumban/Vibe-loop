import { test } from 'node:test'; import assert from 'node:assert/strict';
import { clipSecs, forPage, heard, ownOf, pageAddress, startValues, tell, TYPED } from '../src/lib/liveEngines'; import { LIVE } from '../src/lib/liveEngines.data';
test('the admin\'s value counts only inside its limits; the page gets its own numbers', () => {
  assert.deepEqual(startValues('portalWindow', undefined), { to: 'Lake', r: 92 });
  assert.deepEqual(startValues('portalWindow', { portalTo: 'Loft', portalSize: 500 }), { to: 'Loft', r: 92 });
  assert.deepEqual(startValues('signGlass', { signInk: 'Red', signReplay: false }), { i: 'Gold', rp: false });
  assert.deepEqual(forPage('rackFocus', { b: 130 }), { b: 1.3 }); assert.deepEqual(forPage('titleBehind', { w: 'OOTY', st: 'Solid' }), { w: 'OOTY', st: 'Solid' });
  assert.equal(clipSecs({ liveClipSecs: 99 }), 5); assert.equal(clipSecs({ liveClipSecs: 8 }), 8);
});
test('every engine has a page id, and typed words have a limit', () => {
  assert.equal(new Set(Object.values(LIVE).map(e => e.id)).size, Object.keys(LIVE).length);
  for (const k of Object.keys(LIVE) as (keyof typeof LIVE)[]) { const c = ownOf(k).map(o => o.c); assert.equal(new Set(c).size, c.length); for (const t of TYPED[k] ?? []) assert.ok(t.n > 0 && !c.includes(t.c)); }
});
test('what goes in is one safe call; what comes back is only a picture, a clip or a short word', () => {
  assert.equal(pageAddress('https://a.example/', 'hologram'), 'https://a.example/live-engine?k=hologram');
  const s = tell({ o: { w: 'a"\u2028</script>' } }); assert.ok(!s.includes('\u2028') && s.endsWith('true;')); const got: any[] = []; new Function('window', s)({ LVin: (m: any) => got.push(m) }); assert.deepEqual(got, [{ o: { w: 'a"\u2028</script>' } }]);
  assert.equal(heard('no'), null); assert.equal(heard('{"shot":"https://x.example/a.jpg"}'), null); assert.equal(heard('{"clip":"data:text/html;base64,AAAA"}'), null);
  assert.deepEqual(heard('{"ready":true,"gl":true}'), { ready: true, gl: true }); assert.ok(heard('{"shot":"data:image/jpeg;base64,AAAA"}')); assert.ok(heard('{"clip":"data:video/mp4;codecs=avc1;base64,AAAA"}'));
});
