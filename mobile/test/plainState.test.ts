// Rows showed the server's own words to people ("Gold · past_due", "ad topup", "Outgoing · rejected"). One list says them plainly (lib/plainState.ts).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readdirSync, readFileSync } from 'node:fs';
import { plainKind, plainState } from '../src/lib/plainState.ts';
test('states and kinds in people\'s words; an unknown one still reads as words', () => {
  assert.equal(plainState('past_due'), 'Payment needed'); assert.equal(plainState('captured'), 'Paid'); assert.equal(plainState('revoked'), 'Taken back'); assert.equal(plainState('in_review'), 'Being checked');
  assert.equal(plainState('some_new.state'), 'Some new state'); assert.equal(plainState(null), ''); assert.equal(plainState('constructor'), 'Constructor', 'not something every object has');
  assert.equal(plainKind('ad_topup'), 'Money for ads'); assert.equal(plainKind('focus'), 'Focus'); assert.equal(plainKind('new_device.login'), 'New device login');
  assert.equal(plainState('paid', (k, w) => `${k}=${w}`), 'app.state.paid=Paid', 'through the app\'s words, so it can be translated');
});
test('these pages say no state of the server as it is', () => {
  for (const f of ['Boost', 'Hub', 'Money2', 'MyWallet', 'Payouts', 'RjiAi', 'RjiOutreach', 'Dpdp', 'extras/B11', 'extras/B13', 'extras/B3', 'extras/B4', 'extras/B5', 'extras/B8']) {
    const s = readFileSync(new URL(`../src/screens/${f}.tsx`, import.meta.url), 'utf8');
    assert.doesNotMatch(s, /(?:title|sub)=\{`[^`]*\$\{\w+(?:\.\w+)?\.status(?:\.replace\([^)]*\))?\}|<Tag label=\{\w+(?:\.\w+)?\.status(?:\.toUpperCase\(\))?\}/, f);
  }
});
test('no text anywhere ends in the bare status of a row', () => {
  assert.equal(plainState('pending_review'), 'Being checked'); assert.equal(plainState('lapsed'), 'Ended'); assert.equal(plainState('asked'), 'Waiting for an answer');
  const root = new URL('../src/', import.meta.url).pathname, bad: string[] = [];
  for (const f of readdirSync(root, { recursive: true }) as string[]) if (/\.tsx$/.test(f)) readFileSync(root + f, 'utf8').split('\n').forEach((l, i) => {
    if (/<Text\b[^<]*>(?:[^<]*\}? · )?\{\w+(?:\.\w+)*\.status(?:\.replace\([^)]*\))?\}/.test(l)) bad.push(`${f}:${i + 1}`); });
  assert.deepEqual(bad, []);
});
