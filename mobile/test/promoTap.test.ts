import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { SCHEMES as list, askable, onPhone, schemeOf } from '../src/lib/sisterApps.ts'; import { watchVisit } from '../src/lib/tapVisit.ts';
const fam = [{ id: 'a', link: { appUrl: 'one://home' } }, { id: 'b', link: { appUrl: 'two://home' } }, { id: 'c', link: { appUrl: 'other://x' } }, { id: 'd', link: null }];
test('only addresses the app was built to ask about are asked; the rest stays not known', async () => {
  assert.equal(schemeOf('One://x'), 'one'); assert.equal(schemeOf('https'), ''); assert.deepEqual(askable(fam, ['one', 'two']).map(x => x.id), ['a', 'b']);
  assert.equal(await onPhone(fam, async u => u.startsWith('one'), ['one', 'two']), '&has=a&lacks=b'); assert.equal(await onPhone(fam, async () => { throw new Error(); }, ['one']), '');
});
test('Android and iPhone are told the same list', () => {
  const app = JSON.parse(readFileSync('app.json', 'utf8')).expo; assert.deepEqual(app.ios.infoPlist.LSApplicationQueriesSchemes, list); assert.ok(app.plugins.includes('./plugins/withSisterApps'));
  assert.ok(readFileSync('plugins/withSisterApps.js', 'utf8').includes(`const LIST = [${list.map(x => `'${x}'`).join(', ')}];`));
});
const clock = () => { let t = 0, f: (s: string) => void = () => {}; const q: { at: number; f: () => void; off?: boolean }[] = []; return { e: { on: (g: (s: string) => void) => { f = g; return () => { f = () => {}; }; }, now: () => t, wait: (g: () => void, ms: number) => { const x = { at: t + ms, f: g, off: false }; q.push(x); return () => { x.off = true; }; } },
  go: (ms: number) => { t += ms; for (const x of q) if (!x.off && x.at <= t) { x.off = true; x.f(); } }, app: (s: string) => f(s) }; };
test('a visit is staying five seconds, inside the app or at the page that opened', () => {
  const run = (link: string | null, steps: (c: ReturnType<typeof clock>) => void) => { const c = clock(); let n = 0; watchVisit(link, c.e, () => { n++; }); steps(c); return n; };
  assert.equal(run('loopvib://open/Home', c => c.go(5000)), 1); assert.equal(run('loopvib://open/Home', c => { c.go(2000); c.app('background'); c.go(9000); }), 0);
  assert.equal(run('https://a.in', c => { c.go(500); c.app('background'); c.go(8000); c.app('active'); }), 1); assert.equal(run('https://a.in', c => { c.go(500); c.app('background'); c.go(2000); c.app('active'); }), 0);
  assert.equal(run('https://a.in', c => { c.go(6000); c.app('background'); c.go(9000); c.app('active'); }), 0); assert.equal(run(null, c => c.go(9000)), 0);
});
