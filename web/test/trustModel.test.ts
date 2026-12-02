import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { FALLBACK_SLABS, mergeSlabs, pickSlab, docNeed, docRows, ADV_TYPES, extraNeed, madeWithAi, creativeLabels, showSeal, SEAL_GREEN,
  trustcheckOn, advertiserTypeOn, studioCreativesOn, trustedSealOn, type DocKey, type SlabKey, type Need } from '../src/trustModel.ts';
import { WEB_HOOKS } from '../src/configHooks.ts';

const SLABS: SlabKey[] = ['local', 'regional', 'national', 'charity'];
const DOCS: DocKey[] = ['pan', 'gstin', 'udyam', 'personId', 'charityProof'];

test('every R132 switch is OFF unless exactly true, and listed in WEB_HOOKS', () => {
  for (const [f, k] of [[trustcheckOn, 'adworks.trustcheck'], [advertiserTypeOn, 'adworks.advertiserType'], [studioCreativesOn, 'adworks.studioCreatives'], [trustedSealOn, 'adworks.trustedSeal']] as const) {
    assert.equal(f(undefined), false); assert.equal(f(null), false); assert.equal(f({}), false); assert.equal(f({ [k]: 'true' }), false); assert.equal(f({ [k]: 1 }), false);
    assert.equal(f({ [k]: true }), true); assert.ok(WEB_HOOKS.some(([x]) => x === k), k);
  }
});
test('fallback slabs are ₹179 / ₹449 / ₹1,299 / ₹0', () => {
  assert.deepEqual(FALLBACK_SLABS.map(s => [s.key, s.price]), [['local', 17900], ['regional', 44900], ['national', 129900], ['charity', 0]]);
  assert.deepEqual(mergeSlabs(undefined), FALLBACK_SLABS); assert.deepEqual(mergeSlabs(null), FALLBACK_SLABS); assert.deepEqual(mergeSlabs('x'), FALLBACK_SLABS);
});
test('server prices win; bad prices keep the fallback; charity stays free', () => {
  const m = mergeSlabs({ local: 19900, regional: { price: 49900 }, national: -1, charity: 5000 });
  assert.deepEqual(m.map(s => s.price), [19900, 49900, 129900, 0]);
  assert.deepEqual(mergeSlabs({ local: 1.5, regional: '449' }).map(s => s.price), [17900, 44900, 129900, 0]);
});
test('slab selection', () => {
  assert.equal(pickSlab({}), 'local'); assert.equal(pickSlab({ states: 1 }), 'local'); assert.equal(pickSlab({ states: 2 }), 'regional'); assert.equal(pickSlab({ states: 3 }), 'regional');
  assert.equal(pickSlab({ states: 4 }), 'national'); assert.equal(pickSlab({ wholeIndia: true }), 'national'); assert.equal(pickSlab({ charity: true, wholeIndia: true }), 'charity');
});
test('GSTIN and Udyam can NEVER be Needed, on any slab, whatever the server says', () => {
  for (const slab of SLABS) for (const s of ['needed', 'optional', undefined] as (Need | undefined)[]) {
    assert.equal(docNeed('gstin', slab, s), 'optional'); assert.equal(docNeed('udyam', slab, s), 'optional');
  }
  for (const slab of SLABS) for (const r of docRows(slab, [{ key: 'gstin', state: 'added' }, { key: 'udyam', state: 'in_vault' }])) if (r.key === 'gstin' || r.key === 'udyam') assert.equal(r.need, 'optional');
});
test('PAN and authorised person ID are needed; charity proof only for the charity slab', () => {
  for (const slab of SLABS) { assert.equal(docNeed('pan', slab), 'needed'); assert.equal(docNeed('personId', slab), 'needed'); }
  assert.equal(docNeed('charityProof', 'charity'), 'needed'); assert.equal(docNeed('charityProof', 'local'), 'optional');
  assert.ok(DOCS.every(d => ['needed', 'optional'].includes(docNeed(d, 'local'))));
});
test('documents table reuses vault states; unknown means not added, person ID points to Realmark', () => {
  const r = docRows('local', [{ key: 'pan', state: 'in_vault' }, { key: 'gstin', state: 'added' }, { key: 'udyam', state: 'weird' }]);
  assert.deepEqual(r.map(x => [x.key, x.need, x.state]), [['pan', 'needed', 'in_vault'], ['gstin', 'optional', 'added'], ['udyam', 'optional', 'not_added'], ['personId', 'needed', 'realmark']]);
  assert.equal(docRows('charity', null).at(-1)?.key, 'charityProof'); assert.equal(docRows('local', null).length, 4);
});
test('advertiser types: political needs ECI/MCMC, regulated needs a licence, others nothing extra', () => {
  assert.deepEqual(ADV_TYPES.map(t => t.key), ['individual', 'business', 'agency', 'organisation', 'political', 'regulated']);
  assert.equal(extraNeed('political'), 'eci_mcmc'); assert.equal(extraNeed('regulated'), 'licence');
  for (const k of ['individual', 'business', 'agency', 'organisation'] as const) assert.equal(extraNeed(k), null);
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
  assert.equal(showSeal({}, true), false); assert.equal(SEAL_GREEN, '#1d8a4f');
  const src = readFileSync(new URL('../src/trust.tsx', import.meta.url), 'utf8');
  assert.match(src, /<svg[^>]*viewBox="0 0 24 24"/); assert.doesNotMatch(src, /<img[^>]*seal/i);
});
test('Trustcheck route and nav exist only behind the switches', () => {
  const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8');
  assert.match(app, /seg\[0\] === 'trustcheck' && \(trust \|\| advType\)/); assert.match(app, /trust \|\| advType \? \[\['\/trustcheck'/); assert.match(app, /<Library studio=\{studio\} \/>/);
});
