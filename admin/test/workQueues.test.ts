import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { NAV_GROUP } from '../src/nav.ts';
import { lineParts, urgentFirst, type Meta } from '../src/workMeta.ts';
import { rowTime } from '../src/shopDesk.ts';

const at = (p: string) => new URL(p, import.meta.url);
const pages = ['../src/App.tsx', ...readdirSync(at('../src/pages')).filter(f => f.endsWith('.tsx')).map(f => `../src/pages/${f}`)].map(p => readFileSync(at(p), 'utf8')).join('\n');
/** The one list of the staff's queues is the server's. */
const queues = [...readFileSync(at('../../backend/app/work_meta.py'), 'utf8').matchAll(/^    "(\w+)": (?:_q\("(\w+)", "(\w+)", "([^"]+)"|Queue\("([^"]+)", "(\w+)")(.*)$/gm)].map(m => ({ key: m[1], page: m[3] ?? m[6], name: m[4] ?? m[5], own: m[7].includes('own=True') }));

test('UX 49: every queue shows how long an item waits, how urgent it is, who has it and when it is due', () => {
  assert.ok(queues.length > 55);
  const missing = queues.filter(q => !q.own && ![`q="${q.key}"`, `useWorkMeta('${q.key}'`, `useUrgentFirst('${q.key}'`].some(s => pages.includes(s))).map(q => q.key);
  assert.deepEqual(missing, []);
  const known = new Set(queues.filter(q => !q.own).map(q => q.key));
  for (const [, k] of pages.matchAll(/<WorkLine q="(\w+)"/g)) assert.ok(known.has(k), `${k} is not a queue of the server`);
  for (const [, k] of pages.matchAll(/use(?:UrgentFirst|WorkMeta)\('(\w+)'/g)) assert.ok(known.has(k), `${k} is not a queue of the server`);
  assert.match(pages, /queue = `shop-\$\{desk\.key\}`/);      // and the desks of the shop
});

test('UX 58: every queue on the first page opens a page of the menu', () => {
  assert.deepEqual(queues.filter(q => !(q.page in NAV_GROUP)).map(q => `${q.key}: ${q.page}`), []);
  assert.equal(new Set(queues.map(q => q.name)).size, queues.length);      // two queues never have the same name
});

test('what is urgent or due comes first, the rest stays as the page has it', () => {
  const m: Record<string, Meta> = { c: { priority: 'urgent' }, d: { dueAt: 5 }, e: { dueAt: 2 }, f: { priority: 'low' } };
  assert.deepEqual(urgentFirst(['a', 'f', 'b', 'c', 'd', 'e'], x => m[x]), ['c', 'e', 'd', 'a', 'b', 'f']);
  assert.deepEqual(urgentFirst(['b', 'a'], () => undefined), ['b', 'a']);
});

test('the line under an item says only what is known', () => {
  const now = 100 * 3_600_000;
  assert.deepEqual(lineParts({}, now - 5 * 3_600_000, now), { wait: 'Waiting 5 h', priority: '', tone: 'gray', owner: '', due: '', late: false });
  assert.deepEqual(lineParts({ priority: 'urgent', owner: '@asha', dueAt: now - 3_600_000 }, null, now), { wait: '', priority: 'Urgent', tone: 'red', owner: '@asha has it', due: 'late by 1 h', late: true });
  assert.equal(lineParts({ priority: 'normal' }, now, now).priority, ''); assert.equal(lineParts({}, now, now).wait, 'Just came in');
  assert.equal(rowTime(['Order 5', { at: 7 }, { paise: 100 }, { at: 9 }]), 9); assert.equal(rowTime(['x', null]), undefined);
});
