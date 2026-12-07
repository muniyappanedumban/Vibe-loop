import { test } from 'node:test';
import assert from 'node:assert/strict';
import { adLibraryOn, measureOn, shownTo, siteCode, testResult } from '../src/measureModel.ts';
test('both pages are off unless the server says true', () => { for (const f of [null, {}, { 'adworks.measure': 'yes', 'adworks.adLibrary': 1 }]) { assert.equal(measureOn(f), false); assert.equal(adLibraryOn(f), false); } assert.equal(measureOn({ 'adworks.measure': true }), true); });
test('the website code sends nothing by itself and carries the click ID', () => {
  const sent: string[] = []; const code = siteCode('https://api.example/', 'px_0123abcd').replace(/<\/?script>/g, '');
  const win: { vibeloopEvent?: (e: string, id: string, p?: number) => void } = {}; const store = new Map<string, string>();
  const go = (search: string) => new Function('window', 'location', 'sessionStorage', 'Image', code)(win, { search }, { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => store.set(k, v) }, class { referrerPolicy = ''; set src(v: string) { assert.equal(this.referrerPolicy, 'no-referrer'); sent.push(v); } });
  go('?vlclid=a%2Bb'); assert.equal(sent.length, 0); go(''); win.vibeloopEvent!('purchase', 'A&1', 49900); win.vibeloopEvent!('purchase', ' '); win.vibeloopEvent!('purchase', undefined as never); win.vibeloopEvent!('lead', 'B', 499.5);
  assert.deepEqual(sent, ['https://api.example/measure/px.gif?p=px_0123abcd&e=purchase&eid=A%261&v=49900&vlclid=a%2Bb', 'https://api.example/measure/px.gif?p=px_0123abcd&e=lead&eid=B&v=500&vlclid=a%2Bb']);
});
test('anything but a real ID gives no code', () => assert.equal(siteCode('https://api.example', 'px_"</script>'), ''));
test('who it was shown to', () => assert.equal(shownTo({ countries: [], adultsOnly: true, interests: false }), 'All of India, adults only'));
test('a test event says whether it arrived and what is wrong', () => {
  const t = { event: 'purchase', eventId: 'vltest_1', value: 0, source: 'pixel', click: null, problem: null, at: 1 };
  assert.match(testResult(t), /^Arrived, without/); assert.match(testResult({ ...t, click: true }), /working/); assert.match(testResult({ ...t, click: false }), /wrong or too old/);
  assert.equal(testResult({ ...t, problem: 'unknown event' }), 'Not accepted: unknown event.');
});
