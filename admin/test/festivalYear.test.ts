import { test } from 'node:test';
import assert from 'node:assert/strict';
import { agreed, bySource, iconSays, looked, seenSays, istInput, onIst, signed, waiting, inState, month, up, type Fest, type Year } from '../src/festivalYear.ts';
const f = (id: string, o: Partial<Fest> = {}): Fest => ({ id, name: id, kind: 'festival', cls: 'public', colors: [], look: [], care: '', local: {}, other: {}, pat: [], states: [], fixed: '', months: [], span: [0, 0], fall: '', icon: '', calm: false, districts: [], community: '', note: '', greet: { en: id }, check: [], on: true, changed: false, days: [], use: {}, problems: [], ...o });
const y = { year: 2027, items: [f('republic', { fixed: '01-26', days: [{ date: '2027-01-26', states: [] }] }), f('pongal', { states: ['TN', 'PY'], months: [1] }), f('lohri', { states: ['PB'], months: [1] }), f('eid', { months: [3], days: [{ date: '2027-03-10', states: [] }, { date: '2027-03-11', states: ['KL'] }] })],
  ask: [{ id: 'pongal', date: '2027-01-15', src: 'news', states: [] }, { id: 'x', date: '2027-02-01', src: 'gov', states: [] }], sources: { news: { name: 'N', url: '' }, gov: { name: 'G', url: '', official: true } } } as unknown as Year;
test('a month shows the sure days first, then the ones that wait, for one state', () => {
  assert.deepEqual(month(y, 1, 'TN').map(l => [l.f.id, l.date, l.sure]), [['republic', '2027-01-26', true], ['pongal', '2027-01-15', false]]);
  assert.deepEqual(month(y, 1, 'PB').map(l => [l.f.id, l.date]), [['republic', '2027-01-26'], ['lohri', '']]); assert.deepEqual(month(y, 3, 'KL').map(l => l.date), ['2027-03-10', '2027-03-11']); assert.deepEqual(month(y, 3, 'TN').map(l => l.date), ['2027-03-10']);
  assert.deepEqual(month({ ...y, items: [f('republic', { fixed: '01-26' })] }, 1, '').map(l => [l.date, l.sure]), [['2027-01-26', false]]);      // a fixed day waits for a person too
  assert.deepEqual([signed({ by: 'a' }), signed({ by: 'a', by2: 'b' }), signed({ by: 'a', by2: 'a', alone: true })], ['a', 'a and b', 'a (the owner, both checks)']);
  assert.ok(inState(y.items[0], 'TN') && !inState(y.items[2], 'TN'));
});
test('official lists come first, and the order moves one step', () => { assert.deepEqual(bySource(y).map(s => s.src), ['gov', 'news']); assert.deepEqual(up(['a', 'b', 'c'], 'c'), ['a', 'c', 'b']); assert.deepEqual(up(['a'], 'a'), ['a']); assert.deepEqual(up(['a'], 'z'), ['a', 'z']); });
test('days the lists differ on are never confirmed in one go, and greetings wait for a speaker', () => {
  assert.equal(agreed([{ id: 'a', date: '1', src: 's', states: [], differ: [{ date: '2', src: 't', states: [] }] }, { id: 'b', date: '1', src: 's', states: [] }]).map(a => a.id).join(), 'b');
  const w = { ...y, okay: { 'b|hi': { by: 'x' } }, items: [f('a', { greet: { en: 'A', hi: 'अ' }, check: ['hi'] }), f('b', { greet: { en: 'B', hi: 'ब' }, check: ['hi'] }), f('c', { calm: true, greet: { en: 'C', hi: 'स' }, check: ['hi'] })] } as unknown as Year; assert.deepEqual(waiting(w, 'hi').map(q => q.id), ['a']);
});
test('a planned look is typed in India time on any computer', () => { assert.equal(istInput('2027-01-15T09:00'), Date.UTC(2027, 0, 15, 3, 30)); assert.match(onIst(Date.UTC(2027, 0, 15, 3, 30)), /15 Jan 2027.*9:00/); });
test('the icon and who looked are said plainly', () => {
  const a = f('diwali', { icon: 'Diwali' }), b = f('dhanteras', { icon: 'Diwali' }), all = [a, b, f('onam', { icon: 'Onam' })]; assert.equal(iconSays(b, all), 'It shares the icon Diwali with diwali.'); assert.equal(iconSays(all[2], all), 'It has its own icon, Onam.'); assert.match(iconSays(f('x'), all), /usual icon/); assert.match(iconSays(f('m', { calm: true }), all), /quiet day/);
  const s = (o: object) => f('x', { seen: { by: 'k', at: 1, ok: true, same: true, ...o } }); assert.ok(looked(s({})) && !looked(s({ ok: false })) && !looked(s({ same: false })) && !looked(f('x')) && !looked()); assert.match(seenSays(f('x')), /Nobody/); assert.match(seenSays(s({ same: false })), /again/); assert.match(seenSays(s({ ok: false })), /mended/); assert.match(seenSays(s({})), /fine/);
});
