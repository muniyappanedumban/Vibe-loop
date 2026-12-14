import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { DOCS, SLABS, checkBody, checkLine, docBody, docLine, docProblem, usable, type Draft } from '../src/lib/trust.ts';
const src = (f: string) => readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');
const d = (o: Partial<Draft>): Draft => ({ kind: 'pan', number: 'abcde 1234f', last4: '', fields: { name: 'Priya R' }, files: ['f'], ...o });
test('a good PAN passes and is sent in capitals without spaces', () => { assert.equal(docProblem(d({})), null); assert.deepEqual(docBody(d({})), { kind: 'pan', number: 'ABCDE1234F', fields: { name: 'Priya R' }, files: ['f'] }); });
test('Aadhaar: only the last 4 digits are asked for and sent, never a number typed before', () => {
  const a = d({ kind: 'aadhaar', number: '123412341234', last4: '1234', fields: { name: 'P', yob: '1998', dob: 'x' } }); assert.equal(docProblem(a), null); assert.deepEqual(docBody(a), { kind: 'aadhaar', last4: '1234', fields: { name: 'P', yob: '1998' }, files: ['f'] });
  assert.match(docProblem(d({ kind: 'aadhaar', last4: '12345', fields: { name: 'P', yob: '1998' } }))!, /last 4/);
  for (const v of ['123412341234', '1234 1234 1234', '1234-1234-1234']) assert.match(docProblem(d({ fields: { name: v } }))!, /Aadhaar/);
});
test('a driving licence (13 digits after the state) is not taken for an Aadhaar; a bare 12-digit number is', () => {
  const l = { kind: 'driving_licence', fields: { name: 'P', dob: '21-08-1998' } }; assert.equal(docProblem(d({ ...l, number: 'TN2920200001234' })), null); assert.match(docProblem(d({ ...l, number: '123412341234' }))!, /Aadhaar/);
});
test('a missing field or file is said before anything is sent', () => { assert.match(docProblem(d({ fields: {} }))!, /Name on the PAN/); assert.match(docProblem(d({ files: [] }))!, /photo or PDF/); assert.match(docProblem(d({ number: 'X1' }))!, /ABCPE1234F/); });
test('what the server said is shown with its reason; only documents still in use can back a check', () => {
  assert.equal(docLine({ id: '1', kind: 'pan', last4: '234F', status: 'refused', reason: 'Blurred', reuploadDue: null, validUntil: null, at: 0 }), 'Not accepted · Blurred');
  assert.match(checkLine({ id: '1', kind: 'realmark', scope: 'both', docs: [], status: 'in_review', reason: null, at: 0, decidedAt: null }), /by a person/); for (const s of ['refused', 'withdrawn', 'expired', 'reupload']) assert.equal(usable({ status: s } as any), false, s);
});
test('strictly off, consent before sending, files never through the media library, the picked copy is removed', () => {
  const s = src('screens/MyTrust.tsx'), u = src('lib/trustUpload.ts'); assert.match(s, /features\.trust === true && x\.cfg\.features\[k\] === true/); assert.doesNotMatch(s, /useFeature\(/); assert.match(s, /if \(!ok\) return show\('Please read the notice/); assert.match(s, /checkBody\(\{ kind, slab, scope, docs: pick, notice: c\.notice \}\)/); assert.deepEqual(checkBody({ kind: 'pro', slab: 'local', scope: 'both', docs: ['1'], notice: 'v1' }), { kind: 'pro', scope: 'both', docs: ['1'], consent: true, noticeVersion: 'v1' });
  assert.doesNotMatch(s + u, /uploadMedia|AsyncStorage/); assert.match(u, /if \(!same\(who\)\) throw/); assert.match(u, /x\.delete\(\)/); assert.ok(!('bank' in DOCS), 'payout details have their own page');
});
test('the business check: one size of business is sent with it, GST and Udyam are optional, and it has a switch of its own', () => {
  assert.deepEqual(checkBody({ kind: 'trusted_business', slab: 'local', scope: 'glow', docs: ['1'], notice: 'v1' }).slab, 'local'); assert.deepEqual(SLABS.map(x => x[0]), ['local', 'regional', 'national', 'seva']);
  assert.match(src('screens/MyTrust.tsx'), /x\.kind !== BUSINESS \|\| business/); for (const k of ['gstin', 'udyam']) assert.match(DOCS[k].label, /optional/);
  for (const [kind, number] of [['gstin', '33abcde1234f1z5'], ['udyam', 'UDYAM-TN-01-0000001'], ['business_reg', 'U12345TN2020PTC1']]) assert.equal(docProblem(d({ kind, number, fields: { legalName: 'Lakshmi Bakery' } })), null, kind);
});
test('a small shop: its photo first, then a bill; no number is asked for or sent, the name is optional', () => {
  const s = d({ kind: 'shop_proof', number: 'typed before', fields: {}, files: [] }); assert.match(docProblem(s)!, /photo of your shop first, then a bill/); assert.ok(docProblem({ ...s, files: ['a'] }));
  assert.equal(docProblem({ ...s, files: ['a', 'b'] }), null); assert.deepEqual(docBody({ ...s, files: ['a', 'b'] }), { kind: 'shop_proof', fields: {}, files: ['a', 'b'] });
  assert.match(docProblem({ ...s, fields: { legalName: '1234 1234 1234' }, files: ['a', 'b'] })!, /Aadhaar/);
});
test('an ID photo is sent as bytes (the app\'s fetch refuses a bare { uri }), sign-up offers only its own papers and shows the reason, and the sample PAN is a valid one', () => {
  const u = src('lib/trustUpload.ts'), m = src('screens/MyTrust.tsx'), i = src('screens/IdCheck.tsx');
  assert.match(u, /bytes: \(\) =>/); assert.doesNotMatch(u, /append\('file', \{ uri/);
  assert.match(i, /navigate\('MyTrustDoc', \{ kinds: s\.kinds \}\)/); assert.match(i, /\{s\.reason\}/); assert.match(m, /only\.includes\(key\)/);
  assert.match(DOCS.pan.eg!, /^[A-Z]{3}[PCHFATBLJG][A-Z]\d{4}[A-Z]$/);
});
