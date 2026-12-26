import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs'; import { addressProblem, birthText } from '../src/india.ts';
const read = (f: string) => readFileSync(new URL(`../src/${f}.tsx`, import.meta.url), 'utf8'), pages = read('pages'), on = pages.slice(pages.indexOf('export function Onboard('), pages.indexOf('type Brand ='));
test('Easy ad: a server that does not answer is not "turned off"', () => { assert.match(read('shop'), /export function EasyAd[^]*?useLoad\(readOptions, \[\]\);\n\s*if \(o\.error\) return <ErrorBox error=\{o\.error\} retry=\{o\.reload\} \/>/); });
test('a list of states that did not come can be asked for again', () => {
  for (const f of ['pages', 'extra']) { assert.match(read(f), /<StatesMissing q=\{(states|st)\} \/>/); assert.doesNotMatch(read(f), /'\/geo\/states'\)\.catch/); }
});
test('the short business form can be finished: it asks for the town only, so the address rule of the long form does not stop it', () => {
  assert.equal(addressProblem({ line: '', city: 'Hosur', state: '', pin: '' }), 'Choose the state or union territory.'); assert.match(on, /if \(!short && addrErr\) throw new Error\(addrErr\)/);
});
test('a missing date of birth is asked here, said back in words and saved before the business account', () => {
  assert.equal(birthText('1998-04-12'), '12 April 1998'); assert.match(on, /needsBirth \? <Field label="Your date of birth \*"/);
  assert.ok(on.indexOf("api('/me/birth-date', { method: 'PUT'") < on.indexOf("api('/business/account', { method: 'POST'") && on.includes('It can be set once.'));
});
test('ad groups that are not there lead back to the campaign, not to an endless Try again', () => { assert.match(read('levels'), /status === 404\) return <section[^]*?Back to the campaign/); });
