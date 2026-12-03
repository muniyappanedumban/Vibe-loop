import { test } from 'node:test'; import assert from 'node:assert/strict';
import { area, enquiryCreative, enquiryProblem, partBody, townsProblem } from '../src/lib/adEnquiry.ts';
test('an enquiry ad: one photo, and a form also needs fields and a privacy link', () => {
  const e = { how: 'form' as const, fields: ['name'], privacyUrl: 'https://shop.in/privacy' };
  assert.ok(enquiryProblem(e, [])); assert.ok(enquiryProblem(e, ['video'])); assert.ok(enquiryProblem({ ...e, fields: [] }, ['image'])); assert.ok(enquiryProblem({ ...e, privacyUrl: 'http://x.in' }, ['image']));
  assert.equal(enquiryProblem(e, ['image']), null); assert.equal(enquiryProblem({ ...e, how: 'chat', privacyUrl: '' }, ['video']), null);
  assert.deepEqual(enquiryCreative(e, { title: 'A', body: 'B' }, '/media/med_12ab.jpg').media, [{ mediaId: 'med_12ab' }]);
  assert.equal((enquiryCreative({ ...e, how: 'chat' }, { title: 'A', body: '' }, 'https://x/media/med_1.mp4?t=9') as any).cta, 'Message us');
});
test('area: a place, or towns, or all of India', () => {
  assert.deepEqual(area('', null, 10), {}); assert.deepEqual(area('Erode, Salem,, Erode', null, 10), { cities: ['Erode', 'Salem'] });
  assert.deepEqual(area('Erode', { lat: 11, lng: 77, label: 'Shop' }, 5), { radius: { lat: 11, lng: 77, km: 5, label: 'Shop' } });
});
test('towns: the server limits are said at once', () => {
  assert.equal(townsProblem('Erode, Salem'), null); assert.ok(townsProblem('x'.repeat(61))); assert.ok(townsProblem(Array.from({ length: 51 }, (_, i) => `Town ${i}`).join(',')));
});
test('a refused part is sent again whole, with new words and a new picture', () => {
  const p = { id: 'c', format: 'lead_form', status: 'rejected', title: 'A', body: 'B', cta: 'Contact us', media: [{ mediaId: 'm1' }], leadForm: { fields: ['name'], privacyUrl: 'https://a.in' } };
  assert.deepEqual(partBody(p, ' New ', 'B'), { format: 'lead_form', title: 'New', body: 'B', cta: 'Contact us', url: '', media: [{ mediaId: 'm1' }], leadForm: p.leadForm });
  assert.deepEqual(partBody(p, 'A', 'B', '/media/m2.jpg').media, [{ mediaId: 'm2' }]);
});
