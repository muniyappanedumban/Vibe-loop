import { test } from 'node:test'; import assert from 'node:assert/strict'; import { promoBody, promoForm } from '../src/promoEdit';
const p = { id: 'p1', title: 'Sale', text: 'Now', format: 'card', channel: 'card', media: null, cta: { label: 'Open', deepLink: 'vibeloop://open/Wallet' }, startAt: 1_764_700_012_345, endAt: null, zone: { districts: ['TN:coimbatore'] }, perUserDaily: 2 };
test('an edit sends back everything the form does not show', () => {
  assert.deepEqual(promoBody(p, promoForm(p)), p);
  const b = promoBody(p, { ...promoForm(p), title: ' Big sale ', link: 'https://a.in' });
  assert.equal(b.title, 'Big sale'); assert.deepEqual(b.cta, { label: 'Open', url: 'https://a.in' }); assert.deepEqual(b.zone, p.zone); assert.equal(b.startAt, p.startAt);
  assert.equal(promoBody(p, { ...promoForm(p), label: '', link: '' }).cta, null);
  const both = { ...p, cta: { label: 'Open', url: 'https://a.in', deepLink: 'vibeloop://open/Wallet' } };      // new button text keeps both links
  assert.deepEqual(promoBody(both, { ...promoForm(both), label: 'Go' }).cta, { ...both.cta, label: 'Go' });
  assert.equal(promoBody(p, { ...promoForm(p), end: '2026-12-05T10:00' }).endAt, Date.UTC(2026, 11, 5, 4, 30));
});

test('a drawn map area is sent with the zone; a promotion without one is sent as it was', async () => {
  const { promoBody: body, promoForm: form } = await import('../src/promoEdit.ts');
  const base = { title: 'T', text: '', format: 'card', channel: 'card', media: null, cta: null, startAt: null, endAt: null };
  const plainP = { ...base, zone: { strict: false, states: ['TN'] } };
  assert.deepEqual(body(plainP, form(plainP)).zone, { strict: false, states: ['TN'] });
  const circle = { type: 'circle' as const, lat: 13.08, lng: 80.27, km: 10 };
  const sent = body(plainP, { ...form(plainP), shapes: [circle] });
  assert.deepEqual(sent.zone, { strict: false, states: ['TN'], shapes: [circle] });
  const had = { ...base, zone: { strict: false, states: ['TN'], shapes: [circle] } };
  assert.deepEqual(body(had, { ...form(had), shapes: [] }).zone, { strict: false, states: ['TN'] });      // removed in the form: removed on the server
});
