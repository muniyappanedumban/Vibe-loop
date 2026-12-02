import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { frameBox, shouting, SIZES, MAX_CAPS_RATIO } from '../src/creativeModel.ts';
test('the frame is the largest centred box of the ratio', () => {
  assert.deepEqual(frameBox(200, 100, 1), { left: 25, top: 0, width: 50, height: 100 });
  const p = frameBox(1000, 1000, 1.91); assert.equal(p.left, 0); assert.equal(p.width, 100); assert.ok(Math.abs(p.height - 100 / 1.91) < 1e-9);
  assert.deepEqual(SIZES.map(s => s[0]), ['1:1', '4:5', '9:16', '1.91:1']);
});
test('shouting mirrors the server rule (12+ letters, more than 60% capitals)', () => {
  assert.equal(MAX_CAPS_RATIO, 0.6); assert.equal(shouting('BIG SALE NOW'), false);   // 10 letters
  assert.equal(shouting('HUGE SALE TODAY ONLY'), true); assert.equal(shouting('Huge sale today only at our shop'), false);
  const srv = readFileSync(new URL('../../backend/app/routes_ad_creatives.py', import.meta.url), 'utf8');
  assert.match(srv, /"maxCapsRatio": 0\.6/); assert.match(srv, /len\(letters\) >= 12/);
});
test('the size is a guide only: CreativeIn has no size field and the form sends none', () => {
  const srv = readFileSync(new URL('../../backend/app/routes_ad_creatives.py', import.meta.url), 'utf8');
  const cls = srv.slice(srv.indexOf('class CreativeIn'), srv.indexOf('def _own('));
  assert.doesNotMatch(cls, /aspect|size|crop/i);
  const pages = readFileSync(new URL('../src/pages.tsx', import.meta.url), 'utf8');
  const post = pages.slice(pages.indexOf("`/business/campaigns/${cid}/creatives`, { method: 'POST'"), pages.indexOf('done();', pages.indexOf("`/business/campaigns/${cid}/creatives`, { method: 'POST'")));
  assert.doesNotMatch(post, /size|aspect|crop/i);
});
