import { test } from 'node:test';
import assert from 'node:assert/strict';
import { BUCKETS, audienceText, bucketStep } from '../src/audience.ts';
import { toCsv } from '../src/csv.ts';

test('the audience shows the server band, never an exact count', () => {
  assert.equal(audienceText({ bucket: '1,000–5,000', low: 1000, high: 5000 }), '1,000–5,000 accounts match today.');
  assert.match(audienceText({ bucket: 'fewer than 1,000', low: null, high: 1000 })!, /^Fewer than 1,000 accounts match today/);
  assert.equal(audienceText({ bucket: 'over 5,000,000', low: 5_000_000, high: null }), 'More than 5,000,000 accounts match today.');
  assert.equal(audienceText(null), null);
  assert.equal(bucketStep({ bucket: '10,000–50,000', low: 1, high: 2 }), 4);
  assert.equal(bucketStep({ bucket: 'something new', low: 1, high: 2 }), null);
  assert.equal(BUCKETS.length, 9);
});

test('CSV defuses formula starts (=, +, -, @, tab, CR) and quotes line breaks', () => {
  const out = toCsv([{ a: '=1+1', b: '\tx', c: '\rhi', d: 'plain', e: 'x,y', f: 'a\r\nb' }]).split('\n');
  assert.equal(out[0], 'a,b,c,d,e,f');
  assert.ok(out[1].startsWith(`"'=1+1","'\tx","'\rhi",plain,"x,y","a\r`));
  assert.equal(toCsv([{ n: -5 }]).split('\n')[1], `"'-5"`);
});

test('CSV also defuses a formula after leading spaces and full-width signs', () => {
  for (const v of [' =1+1', '  +SUM(A1)', '＝1+1', '＋1', '－1', '＠x']) assert.match(toCsv([{ v }]).split('\n')[1], /^"'/, JSON.stringify(v));
  assert.equal(toCsv([{ v: 'plain = text' }]).split('\n')[1], 'plain = text');
});

test('a lead form field named like our columns is kept as form_<name>, never overwriting them', async () => {
  const { leadRow } = await import('../src/csv.ts');
  assert.deepEqual(leadRow({ id: 'l1', stage: 'won' }, { id: 'x', stage: 'hot', name: 'Asha' }), { id: 'l1', stage: 'won', form_id: 'x', form_stage: 'hot', name: 'Asha' });
});
