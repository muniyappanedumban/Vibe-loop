import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { frameBox, shouting, SIZES, MAX_CAPS_RATIO, NEW_VERSION, changeNote, cutTo, datesLine, datesProblem, formOf } from '../src/creativeModel.ts';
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

test('cutting a photo keeps the middle and never makes it bigger', () => {
  assert.deepEqual(cutTo(200, 100, frameBox(200, 100, 1)), { x: 50, y: 0, w: 100, h: 100, width: 100, height: 100 });
  const c = cutTo(6000, 4000, frameBox(6000, 4000, 1.91)); assert.equal(c.width, 2048); assert.ok(Math.abs(c.width / c.height - 1.91) < 0.01 && Math.abs(c.w / c.h - 1.91) < 0.01 && c.x === 0 && c.y > 0);
  assert.deepEqual(cutTo(3, 3, frameBox(3, 3, 0.5625)), { x: 1, y: 0, w: 2, h: 3, width: 2, height: 3 });
});

test('a saved version comes back into its form with nothing left behind', () => {
  const v = { format: 'carousel', title: 'Tea', body: 'All day', cta: 'Shop now', url: 'https://tea.example.in', tagline: 'Fresh tea', media: [{ mediaId: 'm1', url: '/media/m1.png', view: '/v/m1', kind: 'image', headline: 'Green', link: 'https://tea.example.in/green' }, { mediaId: 'm2', url: '/media/m2.mp4', kind: 'video', headline: null }, { url: '/gone.png' }] };
  const f = formOf(v, u => `http://x${u}`, ms => `t${ms}`);
  assert.deepEqual(f.media, [{ id: 'm1', url: '/media/m1.png', name: 'Picture 1', local: 'http://x/v/m1', headline: 'Green', link: 'https://tea.example.in/green' }, { id: 'm2', url: '/media/m2.mp4', name: 'Video 2' }]);
  assert.equal(f.words.tagline, 'Fresh tea'); assert.deepEqual([f.format, f.title, f.body, f.cta, f.url], ['carousel', 'Tea', 'All day', 'Shop now', 'https://tea.example.in']);
  const e = formOf({ ...v, format: 'event', media: [], event: { name: 'Fair', place: 'Online', startAt: 5 } }, u => u, ms => `t${ms}`); assert.deepEqual([e.evName, e.evPlace, e.evStart], ['Fair', 'Online', 't5']);
  const l = formOf({ ...v, format: 'lead_form', leadForm: { fields: ['email'], privacyUrl: 'https://p.example.in', thankYou: 'Thanks' } }, u => u, String); assert.deepEqual([l.fields, l.privacyUrl, l.thankYou], [['email'], 'https://p.example.in', 'Thanks']);
  const s = formOf({ ...v, shop: { items: [{ id: 'a' }, { id: 'b' }] }, job: { id: 'j' }, group: { id: 'g' }, service: { id: 's' } }, u => u, String); assert.deepEqual([s.productIds, s.jobId, s.groupId, s.serviceId], ['a,b', 'j', 'g', 's']);
  assert.deepEqual(formOf({ format: 'text', title: '', body: '', cta: 'Learn more', url: '', shop: null, job: null }, u => u, String), { ...NEW_VERSION, format: 'text', cta: 'Learn more', jobId: '', productIds: '', serviceId: '' });      // an item that is gone is chosen again
  assert.match(changeNote('approved')!, /isn’t shown until it has been checked again/); assert.equal(changeNote('draft'), null);
});

test('the dates of one version are checked before they are sent', () => {
  const c = { startAt: 100, endAt: 1000 };
  assert.equal(datesProblem({ from: 200, until: 300 }, c, 50), null); assert.equal(datesProblem({ from: null, until: 300 }, c, 50), null); assert.equal(datesProblem({ from: null, until: null }, c, 50), null);
  assert.match(datesProblem({ from: 300, until: 300 }, c, 50)!, /after the first one/); assert.match(datesProblem({ from: null, until: 40 }, c, 50)!, /not in the past/);
  assert.match(datesProblem({ from: 1000, until: null }, c, 50)!, /outside the dates of the ad/); assert.match(datesProblem({ from: null, until: 100 }, c, 50)!, /outside/);
  assert.deepEqual([datesLine('a', 'b'), datesLine('a', null), datesLine(null, 'b'), datesLine(null, null)], ['Shown from a until b', 'Shown from a', 'Shown until b', 'Choose when this one is shown']);
});
