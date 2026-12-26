import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { reportsOf } from '../src/reportsOf.ts';
const dir = new URL('../src/', import.meta.url), read = (u: URL) => readFileSync(u, 'utf8');
const src = readdirSync(dir, { recursive: true, encoding: 'utf8' }).filter(f => /\.tsx?$/.test(f) && !f.endsWith('ReportFiles.tsx')).map(f => read(new URL(f, dir))).join('\n');
const py = read(new URL('../../backend/app/report_files.py', import.meta.url));

test('report files: every report of the server is shown by a page, so its button appears', () => {
  const reps = [...py.matchAll(/Rep\(f?"[^"]+", (?:"[^"]+"|None), f?"([^"]+)"([^\n]*)/g)].map(m => /page="([^"]+)"/.exec(m[2])?.[1] ?? m[1].replace(/\.csv$/, ''));
  assert.ok(reps.length > 40);
  // the address inside useApi(…), useMore(…), useShows(…) or the finance page's <Read path=…>
  const missing = reps.filter(p => p.endsWith('{id}') ? !src.includes(p.replace('{id}', '${')) : !new RegExp(`(?:(?:use(?:Api|More)(?:<[^\\n]{0,400}?>)?|useShows)\\([^()\\n]{0,60}|path=[^\\n]{0,20}|const path = (?=[^\\n]*useShows\\().)${p.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}['"\`?$]`).test(src));
  assert.deepEqual(missing, []);
});
test('report files: the reports of the open page, each with that page’s filters', () => {
  const f = (paths: string[], all: { name: string; title: string; page: string }[]) => reportsOf(paths, all);
  const all = [{ name: 'refunds', title: 'Refunds', page: '/admin/money/refunds' }, { name: 'journal', title: 'Book', page: '/admin/journal' }, { name: 'trial', title: 'Balance', page: '/admin/journal' }];
  assert.deepEqual(f(['/admin/me/permissions', '/admin/money/refunds?status=failed'], all).map(x => [x.name, x.q]), [['refunds', 'status=failed']]);
  assert.deepEqual(f(['/admin/journal', '/admin/journal/accounts'], all).map(x => [x.name, x.q]), [['journal', ''], ['trial', '']]);
  assert.deepEqual(f([], all), []);
  const one = [{ name: 'desk', title: 'List', page: '/admin/shop/desks/{id}' }];
  assert.deepEqual(f(['/admin/shop/desks/stores?q=a&state=TN'], one).map(x => x.q), ['id=stores&q=a&state=TN']);
  assert.deepEqual([f(['/admin/shop/desks/'], one), f(['/admin/shop/desks/stores/12'], one)], [[], []]);
});
