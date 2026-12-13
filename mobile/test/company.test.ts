import { test } from 'node:test';
import assert from 'node:assert/strict';
import { actions, askable, canAsk, changes, level, meters, onlyOnYes, order, pagesOf, tabsOf, used } from '../src/lib/company.ts';
import fs from 'node:fs';
import { answer, confirm, useDialog } from '../src/lib/dialog.ts';

test('only the pages the server lists', () => { assert.deepEqual(tabsOf(['dashboard', 'brands', 'ads', 'later']), ['home', 'ads']); assert.deepEqual(tabsOf([]), []); });
test('how full a limit is: 0 allowed means full, no limit is never full', () => { assert.equal(used(5, null), null); assert.equal(used(0, 0), 100); assert.equal(used(799, 1000), 79); assert.equal(used(2000, 1000), 100); assert.equal(level(79), 'ok'); assert.equal(level(80), 'near'); assert.equal(level(100), 'full'); });
test('a budget shows only the limits that were set', () => assert.deepEqual(meters({ id: 'b', level: 'brand', ref: 'x', name: 'X', total: null, daily: 0, monthly: 500, spent: 9, spentDay: 1, spentMonth: 8 }), [{ key: 'monthly', spent: 8, limit: 500 }, { key: 'daily', spent: 1, limit: 0 }]));
test('what I can answer comes first', () => { const a = (id: string, at: number, canDecide = false, mine = false) => ({ id, at, canDecide, mine } as any); assert.deepEqual(order([a('old', 1), a('mine', 2, false, true), a('do', 0, true), a('new', 9)]).map(x => x.id), ['do', 'mine', 'new', 'old']); });
test('what can be done with a campaign', () => { assert.deepEqual(actions('draft', []), { send: true, stop: false, resume: false }); assert.deepEqual(actions('sent', [{ status: 'paused' }, { status: 'pending' }]), { send: false, stop: true, resume: true }); assert.deepEqual(actions('stopped', [{ status: 'cancelled' }]), { send: false, stop: false, resume: false }); });
test('a budget request shows each limit that changes, also one that is taken away', () => {
  const ask = (kind: string, items: any[]) => ({ kind, data: { items } } as any);
  assert.deepEqual(changes(ask('budget', [{ level: 'brand', ref: 'x', total: 500, monthly: null, daily: 5, before: { total: null, monthly: 900, daily: 5 } }])), [{ level: 'brand', ref: 'x', parts: [{ key: 'total', from: null, to: 500 }, { key: 'monthly', from: 900, to: null }] }]);
  assert.deepEqual(changes(ask('campaign', [{}])), []); assert.deepEqual(changes({ kind: 'budget', data: null } as any), []);
});
test('asking: only when the server lists it, 2 to 500 characters, and the pages an answer came from', () => {
  assert.equal(canAsk(['dashboard']), false); assert.equal(canAsk(['dashboard', 'rji']), true);
  assert.deepEqual(['', ' a ', 'ok', 'x'.repeat(500), 'x'.repeat(501)].map(askable), [false, false, true, true, false]);
  assert.deepEqual(pagesOf({ kind: 'help', answer: 'A', sources: [{ title: 'Branches' }, {}] }), ['Branches']); assert.deepEqual(pagesOf({ kind: 'none', answer: null }), []);
});
test('an approval goes out only when Approve in the box is pressed', async () => {
  const top = () => useDialog.getState().queue[0]; const box = () => confirm({ title: 'Approve this?', ok: 'Approve' }); let sent = 0; const go = async () => { sent++; }; const gate = { open: false };
  for (const how of ['cancel button', 'outside or back', 'nothing']) {
    const p = onlyOnYes(gate, box, go); const q = top(); answer(q, how === 'cancel button' ? q.buttons[0].value : how === 'nothing' ? undefined : q.cancelValue);
    answer(q, true);      // a late second tap on a question already answered
    assert.equal(await p, false, how); assert.equal(sent, 0, how); assert.equal(useDialog.getState().queue.length, 0);
  }
  const p = onlyOnYes(gate, box, go); assert.equal(await onlyOnYes(gate, box, go), false); assert.equal(useDialog.getState().queue.length, 1, 'a double tap asks once');
  answer(top(), top().buttons[1].value); assert.equal(await p, true); assert.equal(sent, 1);
  assert.equal(await onlyOnYes(gate, () => Promise.resolve('yes' as any), go), false); await assert.rejects(onlyOnYes(gate, () => Promise.reject(new Error('x')), go)); assert.equal(gate.open, false); assert.equal(sent, 1);
});
test('the box: the dark area, Back and the escape gesture all answer Cancel, each button only its own value', () => {
  const d = fs.readFileSync(new URL('../src/components/Dialog.tsx', import.meta.url), 'utf8');
  assert.match(d, /const no = \(\) => reply\(top\.cancelValue\)/); assert.match(d, /onAccessibilityEscape=\{no\}[^>]*onPress=\{no\}/); assert.match(d, /onRequestClose=\{no\}/); assert.doesNotMatch(d, /accessibilityLabel="Cancel"/);      // a tool asked for Cancel pressed the middle of the box instead (vibeloop9, 13 Dec)
  assert.equal(d.match(/reply\(/g)!.length, 2); assert.match(d, /onPress=\{\(\) => reply\(b\.value\)\}/);
  const s = fs.readFileSync(new URL('../src/screens/CompanyPanel.tsx', import.meta.url), 'utf8'); assert.equal(s.match(/approve: true/g)!.length, 1); assert.match(s, /onlyOnYes\(gate, \(\) => confirm\(/);
});
