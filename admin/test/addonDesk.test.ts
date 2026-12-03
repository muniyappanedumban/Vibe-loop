import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { BY_NUMBER, SECTIONS, address, ready } from '../src/addonDesk.ts';

const dir = new URL('../../backend/app/addons/', import.meta.url);
const py = readdirSync(dir).filter(f => f.startsWith('routes_addons_b')).map(f => readFileSync(new URL(f, dir), 'utf8')).join('\n') + readFileSync(new URL('../../backend/app/routes_addons.py', import.meta.url), 'utf8');
const routes = new Set([...py.matchAll(/@\w+\.(get|post|put|delete)\("\/admin\/addons\/([^"]+)"/g)].map(m => `${m[1]} ${m[2].replace(/\{\w+\}/g, '*')}`));
const has = (m: string, p: string) => routes.has(`${m} ${p}`) || routes.has(`${m} ${p.replace(/^(b5|b12)\/\w+\/\*$/, '$1/*/*')}`);

test('add-ons desk: every address it uses is one the server has', () => {
  assert.ok(routes.size > 80);
  for (const x of SECTIONS) {
    assert.ok(has('get', x.path), x.path); if (x.remove) assert.ok(has('delete', `${x.remove}/*`), x.remove);
    if (x.actPath) assert.ok(has('post', `${x.actPath}/*`), x.actPath); if (x.set) assert.ok(has(x.set.method.toLowerCase(), x.set.path), x.set.path);
  }
  for (const [p] of BY_NUMBER) assert.ok(has('delete', `${p}/*`), p);
  assert.equal(address('b2/duels', 'a/b'), '/admin/addons/b2/duels/a%2Fb');
});
test('add-ons desk: odd rows do not break a list, and only complete forms are sent', () => {
  for (const x of SECTIONS) assert.ok(x.say({}).every(t => typeof t === 'string'), x.key);
  const set = SECTIONS.find(x => x.key === 'challenges')!.set!;
  assert.deepEqual(ready(set, { title: 'Sunday run', rules: 'Run', endsAt: '2' }, null, 0).body, { title: 'Sunday run', rules: 'Run', endsAt: 172_800_000 });
  assert.ok(ready(set, { title: 'Sunday run', rules: 'Run', endsAt: '31' }, null, 0).problem); assert.ok(ready(set, { title: '', rules: 'Run', endsAt: '2' }, null, 0).problem);
  assert.deepEqual(ready(SECTIONS.find(x => x.key === 'photo')!.set!, { title: 'Rain' }, { week: '2026-W50' }, 0).body, { week: '2026-W50', title: 'Rain', hint: '' });
});
