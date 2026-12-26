import { test } from 'node:test';
import assert from 'node:assert/strict';
import { adForm, adFormGap } from '../src/lib/adForm';

const c = { id: 'c1', format: 'lead_form', leadForm: { fields: ['name', 'phone'], privacyUrl: 'https://shop.example/privacy', keptDays: 90 } };
test('a form is shown only for a lead-form ad with fields we know and a privacy page', () => {
  assert.deepEqual(adForm(c), { id: 'c1', fields: ['name', 'phone'], privacyUrl: 'https://shop.example/privacy', keptDays: 90 });
  assert.equal(adForm({ ...c, leadForm: { ...c.leadForm, toList: true } })?.toList, true);      // the form then says where the answers also go
  assert.equal(adForm({ ...c, format: 'image' }), null);
  assert.equal(adForm({ ...c, leadForm: { ...c.leadForm, fields: ['name', 'aadhaar'] } }), null);
  assert.equal(adForm({ ...c, leadForm: { ...c.leadForm, fields: [] } }), null);
  assert.equal(adForm({ ...c, leadForm: { ...c.leadForm, privacyUrl: 'javascript:alert(1)' } }), null);
  assert.equal(adForm({ ...c, leadForm: { ...c.leadForm, keptDays: undefined } }), null);
  assert.equal(adForm(null), null);
});
test('the first field that is missing or wrong is named, as on the server', () => {
  assert.equal(adFormGap(['name', 'phone'], { name: ' ' }), 'name');
  assert.equal(adFormGap(['name', 'phone'], { name: 'Asha', phone: '98765 432' }), 'phone');
  assert.equal(adFormGap(['email'], { email: 'asha.example' }), 'email');
  assert.equal(adFormGap(['name', 'phone', 'email', 'city'], { name: 'Asha', phone: '+91 98765 43210', email: 'a@b.in', city: 'Pune' }), null);
});
