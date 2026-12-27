import { test } from 'node:test';
import assert from 'node:assert/strict';
import { reportQuery, type Asked } from '../src/shopReports.ts';

const f: Asked = { name: 'tables', kind: 'month', day: '2026-12-27', to: '', state: '', district: '', service: '' };
test('a report asks only for what it can be narrowed by', () => {
  assert.equal(reportQuery(f, true, []), 'tables?kind=month&day=2026-12-27');
  const g = { ...f, state: 'TN', district: 'TN:dharmapuri', service: 'quick' };
  assert.equal(reportQuery(g, false, []), 'tables?kind=month&day=2026-12-27');
  assert.equal(reportQuery(g, true, ['quick']), 'tables?kind=month&day=2026-12-27&state=TN&district=TN%3Adharmapuri&service=quick');
});
test('own dates need both days in order', () => {
  assert.equal(reportQuery({ ...f, kind: 'dates' }, true, []), null);
  assert.equal(reportQuery({ ...f, kind: 'dates', to: '2026-12-01' }, true, []), null);
  assert.equal(reportQuery({ ...f, kind: 'dates', to: '2026-12-31' }, true, []), 'tables?kind=dates&day=2026-12-27&to=2026-12-31');
  assert.equal(reportQuery({ ...f, day: '' }, true, []), null);
});
