import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { TRUST_SLABS, mergeSlabs, pickSlab, docNeed, docRows, ADV_TYPES, extraNeed, madeWithAi, creativeLabels, showSeal, SEAL_GREEN,
  sizeText, studioFits, trustcheckOn, advertiserTypeOn, studioCreativesOn, trustedSealOn, type DocKey, type SlabKey, type Need } from '../src/trustModel.ts';
import { WEB_HOOKS } from '../src/configHooks.ts';

const SLABS: SlabKey[] = ['local', 'regional', 'national', 'seva'];
const DOCS: DocKey[] = ['pan', 'gstin', 'udyam', 'personId', 'charityProof'];

test('every R132 switch is OFF unless exactly true, and listed in WEB_HOOKS', () => {
  for (const [f, k] of [[trustcheckOn, 'adworks.trustcheck'], [advertiserTypeOn, 'adworks.advertiserType'], [studioCreativesOn, 'adworks.studioCreatives'], [trustedSealOn, 'adworks.trustedSeal']] as const) {
    assert.equal(f(undefined), false); assert.equal(f(null), false); assert.equal(f({}), false); assert.equal(f({ [k]: 'true' }), false); assert.equal(f({ [k]: 1 }), false);
    assert.equal(f({ [k]: true }), true); assert.ok(WEB_HOOKS.some(([x]) => x === k), k);
  }
});
test('no published price: no amount is shown (the prototype prices were samples); charity is ₹0', () => {
  assert.deepEqual(TRUST_SLABS.map(s => [s.key, s.price]), [['local', null], ['regional', null], ['national', null], ['seva', 0]]);
  assert.deepEqual(mergeSlabs(undefined), TRUST_SLABS); assert.deepEqual(mergeSlabs(null), TRUST_SLABS); assert.deepEqual(mergeSlabs('x'), TRUST_SLABS);
});
test('published prices are used; bad ones count as not published; seva stays free', () => {
  const m = mergeSlabs({ local: 19900, regional: { price: 49900 }, national: -1, seva: 5000 });
  assert.deepEqual(m.map(s => s.price), [19900, 49900, null, 0]);
  assert.deepEqual(mergeSlabs({ local: 1.5, regional: '449' }).map(s => s.price), [null, null, null, 0]);
});
test('slab selection', () => {
  assert.equal(pickSlab({}), 'local'); assert.equal(pickSlab({ states: 1 }), 'local'); assert.equal(pickSlab({ states: 2 }), 'regional'); assert.equal(pickSlab({ states: 3 }), 'regional');
  assert.equal(pickSlab({ states: 4 }), 'national'); assert.equal(pickSlab({ wholeIndia: true }), 'national'); assert.equal(pickSlab({ charity: true, wholeIndia: true }), 'seva');
});
test('GSTIN and Udyam can NEVER be Needed, on any slab, whatever the server says', () => {
  for (const slab of SLABS) for (const s of ['needed', 'optional', undefined] as (Need | undefined)[]) {
    assert.equal(docNeed('gstin', slab, s), 'optional'); assert.equal(docNeed('udyam', slab, s), 'optional');
  }
  for (const slab of SLABS) for (const r of docRows(slab, [{ key: 'gstin', state: 'added' }, { key: 'udyam', state: 'in_vault' }])) if (r.key === 'gstin' || r.key === 'udyam') assert.equal(r.need, 'optional');
});
test('PAN and authorised person ID are needed; charity proof only for the seva (charity) slab', () => {
  for (const slab of SLABS) { assert.equal(docNeed('pan', slab), 'needed'); assert.equal(docNeed('personId', slab), 'needed'); }
  assert.equal(docNeed('charityProof', 'seva'), 'needed'); assert.equal(docNeed('charityProof', 'local'), 'optional');
  assert.ok(DOCS.every(d => ['needed', 'optional'].includes(docNeed(d, 'local'))));
});
test('documents table reuses vault states; unknown means not added, person ID points to Realmark', () => {
  const r = docRows('local', [{ key: 'pan', state: 'in_vault' }, { key: 'gstin', state: 'added' }, { key: 'udyam', state: 'weird' }]);
  assert.deepEqual(r.map(x => [x.key, x.need, x.state]), [['pan', 'needed', 'in_vault'], ['gstin', 'optional', 'added'], ['udyam', 'optional', 'not_added'], ['personId', 'needed', 'realmark']]);
  assert.equal(docRows('seva', null).at(-1)?.key, 'charityProof'); assert.equal(docRows('local', null).length, 4);
});
test('advertiser types: political needs ECI/MCMC, regulated needs a licence, others nothing extra', () => {
  assert.deepEqual(ADV_TYPES.map(t => t.key), ['individual', 'business', 'agency', 'org', 'political', 'regulated']);
  assert.equal(extraNeed('political'), 'eci_mcmc'); assert.equal(extraNeed('regulated'), 'licence');
  for (const k of ['individual', 'business', 'agency', 'org'] as const) assert.equal(extraNeed(k), null);
  assert.match(ADV_TYPES.find(t => t.key === 'political')!.needs!, /ECI/); assert.match(ADV_TYPES.find(t => t.key === 'political')!.needs!, /MCMC/);
});
test('"Made with AI" can never be removed', () => {
  assert.equal(madeWithAi({ ai: true, madeWith: 'Poster' }), true); assert.equal(madeWithAi({ madeWith: 'AI voice' }), true); assert.equal(madeWithAi({ madeWith: 'Graphics studio' }), false);
  assert.deepEqual(creativeLabels({ ai: true, madeWith: 'x' }, []), ['Made with AI']);
  assert.deepEqual(creativeLabels({ ai: true, madeWith: 'x' }, ['Promo']), ['Made with AI', 'Promo']);
  assert.deepEqual(creativeLabels({ madeWith: 'Graphics studio' }, ['Made with AI', 'Promo']), ['Promo']);
});
test('seal shows only with the switch on and a server-confirmed trusted business; own SVG, green', () => {
  assert.equal(showSeal({ 'adworks.trustedSeal': true }, true), true); assert.equal(showSeal({ 'adworks.trustedSeal': true }, 'yes'), false);
  assert.equal(showSeal({}, true), false); assert.equal(SEAL_GREEN, '#1638B8');
  const src = readFileSync(new URL('../src/trust.tsx', import.meta.url), 'utf8');
  assert.match(src, /<svg[^>]*viewBox="0 0 24 24"/); assert.doesNotMatch(src, /<img[^>]*seal/i);
});
test('Trustcheck route and nav exist only behind the switches', () => {
  const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8') + readFileSync(new URL('../src/workspace.tsx', import.meta.url), 'utf8');      // shell + workspace (27 Dec)
  assert.match(app, /seg\[0\] === 'trustcheck' && \(trust \|\| advType\)/); assert.match(app, /trust \|\| advType \? \[\['\/trustcheck'/); assert.match(app, /<Library studio=\{studio\} magic=\{magicOn\(f\)\} \/>/);
});
import { trustcheckBody, vaultFromServer, liveDocIds, needsFromServer, slabPricesFromCatalogue, latestTrustcheck, hasTrustedSeal } from '../src/trustModel.ts';
test('server contract §12: vault docs map to table states, best state per document', () => {
  const v = vaultFromServer([{ id: '1', kind: 'pan', status: 'accepted' }, { id: '2', kind: 'gstin', status: 'in_review' }, { id: '3', kind: 'business_reg', status: 'refused' },
    { id: '4', kind: 'passport', status: 'withdrawn' }, { id: '5', kind: 'aadhaar', status: 'added' }, { id: '6', kind: 'selfie', status: 'accepted' }]);
  assert.deepEqual(docRows('local', v).map(r => [r.key, r.state]), [['pan', 'in_vault'], ['gstin', 'added'], ['udyam', 'not_added'], ['personId', 'added']]);
  assert.deepEqual(liveDocIds([{ id: 'a', kind: 'pan', status: 'accepted' }, { id: 'b', kind: 'pan', status: 'expired' }, { id: 'c', kind: 'gstin', status: 'in_review' }]), ['a', 'c']);
  assert.equal(liveDocIds(Array.from({ length: 9 }, (_, i) => ({ id: String(i), kind: 'pan', status: 'added' }))).length, 6);
});
test('server needs can never make GSTIN or Udyam Needed', () => {
  const n = needsFromServer([{ item: 'gstin', level: 'needed' }, { item: 'business_reg', level: 'needed' }, { item: 'charity_reg', level: 'needed' }, { item: 'pan', level: 'off' }]);
  assert.equal(n.gstin, undefined); assert.equal(n.udyam, undefined); assert.equal(n.charityProof, 'needed');
  const rows = docRows('national', null, { ...n, gstin: 'needed', udyam: 'needed' });
  assert.equal(rows.find(r => r.key === 'gstin')!.need, 'optional'); assert.equal(rows.find(r => r.key === 'udyam')!.need, 'optional'); assert.equal(rows.find(r => r.key === 'charityProof')?.need, undefined);
  assert.equal(docRows('national', null, n).length, 4);
});
test('catalogue prices feed the slabs; seva stays free', () => {
  assert.deepEqual(mergeSlabs(slabPricesFromCatalogue({ 'trust.trustcheck.local': 19900, 'trust.trustcheck.national': 99900, 'trust.trustcheck.seva': 100 })).map(s => s.price), [19900, null, 99900, 0]);
  assert.deepEqual(slabPricesFromCatalogue({ 'trusted_business.local': 19900, trusted_business_national: 1 }), {});   // old guessed codes are ignored
  assert.deepEqual(slabPricesFromCatalogue(null), {});
});
test('Trustcheck start body: kind trusted_business, slab, consent true and the notice version', () => {
  assert.deepEqual(trustcheckBody('seva', ['d1'], 'n7'), { kind: 'trusted_business', slab: 'seva', scope: 'glow', docs: ['d1'], consent: true, noticeVersion: 'n7' });
  assert.equal(trustcheckBody('local', ['d1'], 'n7', 'o1').orderId, 'o1');
});
test('latest Trustcheck and seal come only from trusted_business entries', () => {
  assert.equal(latestTrustcheck([{ id: 'a', kind: 'realmark', status: 'approved', at: 9 }, { id: 'b', kind: 'trusted_business', status: 'in_review', at: 2 }, { id: 'c', kind: 'trusted_business', status: 'refused', at: 1 }])?.id, 'b');
  assert.equal(latestTrustcheck([]), null);
  assert.equal(hasTrustedSeal([{ type: 'trusted_business', status: 'active' }]), true); assert.equal(hasTrustedSeal([{ type: 'trusted_business', status: 'revoked' }, { type: 'realmark', status: 'active' }]), false);
});
test('advertiser kind "org" matches PUT /business/account/kind (not the older R26 advertiserType)', () => {
  assert.ok(ADV_TYPES.some(t => t.key === 'org' && t.name === 'Organisation / NGO'));
  const api = readFileSync(new URL('../src/trustApi.ts', import.meta.url), 'utf8');
  assert.match(api, /'\/business\/account\/kind', \{ method: 'PUT', body: \{ kind \} \}/); assert.doesNotMatch(api, /account\/type/); assert.match(api, /'\/me\/trust\/checks', \{ method: 'POST', body \}/);
  assert.match(api, /e\.status === 404 \|\| e\.status === 405 \|\| e\.status === 501/);
});

test('Studio files offered for an ad: the right kind, never an AI-made one', () => {
  const c = (id: string, kind: string, x = {}) => ({ id, title: id, madeWith: 'Studio', status: 'done', kind, mediaId: id, ...x });
  const all = [c('v', 'video'), c('a', 'audio'), c('i', 'image'), c('ai', 'video', { ai: true }), c('none', 'video', { mediaId: undefined })]; const ids = (f: string) => studioFits(all, f).map(x => x.id).join();
  assert.deepEqual(['video', 'flick', 'audio', 'image', 'banner_ad', 'carousel', 'text'].map(ids), ['v', 'v', 'a,i', 'i', 'i', 'v,i', '']);
  assert.deepEqual([sizeText(3_145_728), sizeText('1080p'), sizeText(undefined)], ['3.0 MB', '1080p', '—']);
});
