import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { grievanceView, SUPPORT_EMAIL } from '../src/grievanceModel.ts';

test('R125 J10: never blank: no answer, unpublished or no contacts all say how to complain, with the support email', () => {
  for (const d of [null, undefined, { configured: false, contacts: [] }, { configured: true, contacts: [{ type: 'email', value: '  ' }] }]) {
    const g = grievanceView(d as never);
    assert.equal(g.pending, true); assert.match(g.body, /complaint.*Helpdesk or by email/); assert.doesNotMatch(g.title + g.body, /soon/); assert.deepEqual(g.contacts.map(c => c.href), [`mailto:${SUPPORT_EMAIL}`]);
  }
});
test('R125 J10: published officer shows name, contacts and the committed times', () => {
  const g = grievanceView({ configured: true, title: 'Grievance Officer: A. Kumar', body: 'Bengaluru', ackHours: 24, resolveDays: 15,
    contacts: [{ type: 'email', label: 'Email', value: 'grievance@dendo.store' }, { type: 'phone', value: '+91 80 1234 5678' }, { type: 'link', value: 'javascript:alert(1)' }] });
  assert.equal(g.pending, false); assert.equal(g.title, 'Grievance Officer: A. Kumar');
  assert.deepEqual(g.contacts.map(c => c.href), ['mailto:grievance@dendo.store', 'tel:+918012345678', undefined]);   // a non-https link is text, never a link
  assert.match(g.times, /24 hours.*15 days/);
});
test('R125 J10: every page footer and Help & support carry the block, read from /speakup/grievance-officer', () => {
  const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
  assert.match(src('workspace.tsx'), /<main id="main"[^>]*>(?:<Keeping\.Provider [^\n]*?>)?\{body\}(?:<\/Keeping\.Provider>)?<Grievance \/><\/main>/);
  assert.match(src('support.tsx'), /<Grievance full \/>/);
  assert.match(src('App.tsx'), /<SignIn \/><div className="page narrow"><Grievance signedOut \/><\/div>/);   // signed out too (vibeloop5)
  assert.match(src('grievance.tsx'), /'\/speakup\/grievance-officer'/);
});
