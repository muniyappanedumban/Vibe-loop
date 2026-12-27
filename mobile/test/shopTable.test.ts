import assert from 'node:assert/strict';
import { test } from 'node:test';
import { change, floorsOf, fresh, inside, join, without, wrong, type Drawn } from '../src/lib/shopTableRules';
const T = (no: string, v: Partial<Drawn> = {}): Drawn => ({ no, floor: '', area: '', seats: 4, least: 1, marks: [], joins: [], x: 0, y: 0, w: 12, h: 12, ...v });
test('a new number is written in the tables joined to it', () => { const ts = change(join([T('1'), T('2')], 0, '2'), 1, { no: '7' }); assert.deepEqual(ts.map(t => t.joins), [['7'], ['1']]); });
test('joined on both sides or on none; another floor or a table taken away leaves nobody joined', () => { const a = join([T('1'), T('2')], 0, '2'); assert.deepEqual(join(a, 1, '1').map(t => t.joins), [[], []]); assert.deepEqual(change(a, 0, { floor: 'Up' }).map(t => t.joins), [[], []]); assert.deepEqual(without(a, 0)[0].joins, []); });
test('a table stays on the floor', () => { const t = inside(T('1', { x: 140, y: -4, w: 200 })); assert.deepEqual([t.x, t.y, t.w], [40, 0, 60]); });
test('new tables get a free number, and mistakes are named', () => { assert.equal(fresh([T('1'), T('3')], '').no, '4'); assert.equal(wrong([T('1'), T('1 ')]), '1'); assert.equal(wrong([T('5', { least: 6 })]), '5'); assert.equal(wrong([T('1')]), null); assert.deepEqual(floorsOf([T('1', { floor: 'Up' }), T('2')]), ['', 'Up']); });
