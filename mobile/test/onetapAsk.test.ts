// One Tap requests: the fields of each kind, the key that makes a double tap one request, and screens that show nothing while the switches are off and never claim a booking.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { addAsks, bodyOf, FIELDS, indiaDay, keyFor, KINDS, kindsOf, type Ask } from '../src/lib/onetapAsk';
import { rowShown } from '../src/lib/meGate';
import { sectionOn } from '../src/lib/sectionSwitches';
const at = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
const NOW = Date.UTC(2026, 11, 14, 20, 0);      // 15 Dec, 01:30 in India

test('only known kinds that are on', () => { assert.deepEqual(kindsOf(['parcel', 'flights', 'rockets']), ['flights', 'parcel']); assert.deepEqual(kindsOf([]), []); assert.deepEqual(kindsOf(null), []); });
test('each kind sends exactly its own fields', () => {
  assert.equal(indiaDay(NOW), '2026-12-15');
  assert.deepEqual(bodyOf('flights', { from: ' Salem ', to: 'Delhi', date: '15-12-2026', people: '2', junk: 'x' }, null, NOW), { body: { from: 'Salem', to: 'Delhi', date: '2026-12-15', people: 2 } });
  assert.deepEqual(bodyOf('hotels', { town: 'Ooty', from: '20-12-2026', to: '22-12-2026', people: '1' }, null, NOW), { body: { town: 'Ooty', from: '2026-12-20', to: '2026-12-22', people: 1 } });
  assert.deepEqual(bodyOf('grocery', { items: 'rice\nmilk' }, null, NOW), { body: { items: 'rice\nmilk' } });
  assert.deepEqual(bodyOf('gifts', { occasion: 'Birthday', what: 'Pot', by: '20-12-2026' }, null, NOW), { body: { occasion: 'Birthday', what: 'Pot', by: '2026-12-20' } });
  assert.deepEqual(bodyOf('parcel', { from: 'Salem', to: 'Hosur', size: 'small' }, null, NOW), { body: { from: 'Salem', to: 'Hosur', size: 'small' } });
  assert.deepEqual(bodyOf('deals', { question: 'On Sunday?' }, 'bu_1', NOW), { body: { question: 'On Sunday?', offer: 'bu_1' } });
});
test('what is not right is named, with its field', () => {
  const f = { from: 'Salem', to: 'Delhi', date: '20-12-2026', people: '2' }; const why = (x: object) => bodyOf('flights', { ...f, ...x }, null, NOW);
  assert.deepEqual(why({ from: ' ' }), { field: 'from', why: 'empty' }); assert.deepEqual(why({ date: '14-12-2026' }), { field: 'date', why: 'date' }); assert.deepEqual(why({ date: '31-02-2027' }), { field: 'date', why: 'date' });
  assert.deepEqual(why({ date: '20-12-2028' }), { field: 'date', why: 'date' }); for (const people of ['0', '21', 'two']) assert.deepEqual(why({ people }), { field: 'people', why: 'people' }); assert.deepEqual(why({ to: 'salem' }), { field: 'to', why: 'same' });
  assert.deepEqual(bodyOf('hotels', { town: 'Ooty', from: '20-12-2026', to: '20-12-2026', people: '1' }, null, NOW), { field: 'to', why: 'order' });
  assert.deepEqual(bodyOf('parcel', { from: 'A', to: 'B', size: 'huge' }, null, NOW), { field: 'size', why: 'empty' }); assert.deepEqual(bodyOf('deals', { question: 'x' }, null, NOW), { field: 'offer', why: 'empty' });
});
test('the same contents keep their key, other contents get a new one', () => {
  let n = 0; const random = (len: number) => new Uint8Array(len).fill(++n); const a = keyFor(null, 'x', random);
  assert.match(a.key, /^[A-Za-z0-9_-]{16,32}$/); assert.equal(keyFor(a, 'x', random), a); assert.notEqual(keyFor(a, 'y', random).key, a.key);
});
test('an older page is added at the end, one seen again is refreshed in its place', () => {
  const r = (id: string, state = 'new') => ({ id, state }) as Ask; assert.deepEqual(addAsks([r('a'), r('b')], [r('b', 'done'), r('c')]).map(x => [x.id, x.state]), [['a', 'new'], ['b', 'done'], ['c', 'new']]);
});
test('the fields are the server’s', () => {
  const py = at('../../backend/app/onetap_requests.py'); const block = py.slice(py.indexOf('FIELDS = {'), py.indexOf('SIZES = '));
  for (const k of KINDS) { const line = new RegExp(`"${k}": \\((\\(.*?\\)),?\\)`).exec(block)![1]; const server = [...line.matchAll(/\("(\w+)", "(\w+)", (\d+)\)/g)].filter(m => m[2] !== 'offer');
    assert.deepEqual(FIELDS[k].map(f => [f.name, f.type]), server.map(m => [m[1], m[2]]), k);
    for (const m of server) if (+m[3]) assert.equal(FIELDS[k].find(f => f.name === m[1])!.max, +m[3], `${k}.${m[1]}`); }
});
test('OFF shows nothing: the row, the pages and the part of the One Tap page', () => {
  const row = /\{ route: 'OneTap'[^}]*needs: '([^']+)'/.exec(at('../src/screens/MeSections.tsx'))!; assert.equal(row[1].split('|').length, 6);
  assert.equal(rowShown({ route: 'OneTap', needs: row[1] }, {}, {}, []), false); assert.equal(rowShown({ route: 'OneTap', needs: row[1] }, { oneTapGifts: true }, {}, []), true);
  assert.equal(rowShown({ route: 'OneTap', needs: row[1] }, { oneTapGifts: true, 'glow.oneTapGifts': false }, {}, []), false);
  for (const r of ['OneTap', 'OneTapShop']) { assert.equal(sectionOn(r, {}), false); assert.equal(sectionOn(r, { oneTap: true }), true); }
  assert.match(at('../src/screens/OneTapAsk.tsx'), /if \(!kinds\.length\) return null;/);
});
test('no words of a booking or a payment that did not happen', () => {
  const said = [...at('../src/screens/OneTapAsk.tsx').matchAll(/\$t\("[^"]+", "((?:[^"\\]|\\.)*)"\)/g)].map(m => m[1]); assert.ok(said.length > 60);
  for (const s of said) if (/\b(book(ed|ing)?|paid|pay|payment|ticket|confirmed|reserved|rating)\b/i.test(s)) assert.match(s, /^You send a request\. Nothing is booked or paid here/);
});
