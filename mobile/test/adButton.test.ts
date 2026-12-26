// An ad's button calls, opens a chat or joins a group only when the ad is for that; otherwise it opens the ad's page.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { adButton } from '../src/lib/adButton';
const ON = { adCallButton: true, publicGroups: true }; const link = { does: 'link', title: 'Learn more', url: 'https://x.in' };
const ad = (phone?: string | null, o: object = {}) => ({ cta: 'Learn more', url: 'https://x.in', creative: { phone }, ...o });
test('Call now: the number of the ad, only while the switch is ON', () => {
  assert.deepEqual(adButton(ad('+91 98765-43210'), ON), { does: 'call', title: 'Call now', url: 'tel:+919876543210', phone: '+919876543210' });
  assert.equal(adButton(ad('+919876543210', { url: null }), ON)?.does, 'call'); assert.deepEqual(adButton(ad('+919876543210'), {}), link);
});
test('anything that is not a plain number is never dialled, and a link never promises a call, a chat or a group', () => {
  for (const n of ['*21*9876543210#', '112', 'javascript:1', '9876543210,,1', '', null, undefined]) assert.deepEqual(adButton(ad(n, { cta: 'Call now' }), ON), link, String(n));
  for (const cta of ['Message us', 'Join group']) assert.deepEqual(adButton(ad(null, { cta }), ON), link);
  assert.equal(adButton(ad(null, { url: null }), ON), null); assert.equal(adButton(null, ON), null); assert.equal(adButton({ cta: 'Shop now', url: 'https://x.in' }, ON)?.title, 'Shop now');
});
test('Message us and Join group: by the ad\'s format, and a group only while public groups are ON', () => {
  assert.deepEqual(adButton({ creative: { id: 'cr1', format: 'click_to_chat' } }, {}), { does: 'chat', title: 'Message us', id: 'cr1' });
  const g = { url: null, creative: { id: 'cr2', format: 'group_invite', group: { id: 'cv1', title: 'Chess' } } };
  assert.deepEqual(adButton(g, ON), { does: 'group', title: 'Join group', id: 'cv1', group: 'Chess' }); assert.equal(adButton(g, {}), null);
});
test('a lead-form ad opens its form only while the switch is ON; otherwise its page', () => {
  const lead = ad(null, { cta: 'Sign up', creative: { id: 'cr3', format: 'lead_form', leadForm: { fields: ['name'], privacyUrl: 'https://x.in/p', keptDays: 90 } } });
  assert.deepEqual(adButton(lead, { adLeadForm: true }), { does: 'form', title: 'Sign up', form: { id: 'cr3', fields: ['name'], privacyUrl: 'https://x.in/p', keptDays: 90 } });
  assert.equal(adButton(lead, {})?.does, 'link'); assert.equal(adButton(ad(null), { adLeadForm: true })?.does, 'link');
});
test('every ad place uses the one button; joining is asked first', () => {
  const s = readFileSync(new URL('../src/components/Sponsored.tsx', import.meta.url), 'utf8');
  assert.equal((s.match(/useAdButton\(ad, ev\.click\)/g) ?? []).length, 4); assert.equal((s.match(/Linking\.openURL/g) ?? []).length, 1); assert.match(s, /b\.does === 'group' && !sure\) return setSure\(true\)/); assert.ok(s.indexOf('if (inIt())') > 0 && s.indexOf('if (inIt())') < s.indexOf('return setSure(true)'), 'a member goes to the chat, unasked');
});

test('View profile and Follow us open the business\'s own profile, only when the server says whose; no link is needed', () => {
  const p = { url: null, profile: { id: 'u_1' } };
  for (const cta of ['View profile', 'Follow us']) assert.deepEqual(adButton({ ...p, cta }, {}), { does: 'profile', title: cta, id: 'u_1' });
  assert.equal(adButton({ url: null, cta: 'View profile' }, {}), null); assert.equal(adButton({ ...p, cta: 'Shop now' }, {}), null);      // nothing to open: no button, never a dead one
});
test('a Learn Route ad opens our own page of the listing, also when it has a link', () => {
  assert.deepEqual(adButton({ url: 'https://x.in', learnRoute: { id: 'lr_1', name: 'Hall' } }, {}), { does: 'learn', title: 'Open in Learn Route', id: 'lr_1' });
});
