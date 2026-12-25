// Learn Route of the admin panel (owner 23 Dec): every page has a route, tasks name real pages, everyday words find the right page.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { POPULAR, TASKS, WORDS, asText, find, readPlace, readTicks, saveTicks, taskLink, type WfPage } from '../src/wayfinder.ts';
import { sectionOf, subOf } from '../src/adminSections.ts'; import { HELP, HIDDEN_PAGES } from '../src/nav.ts';

const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8'); const a = app.indexOf('export const PAGES = [');
const pages: WfPage[] = [...app.slice(a, app.indexOf('\n];', a)).matchAll(/^\s*\['([a-z0-9]+)',\s*'([^']+)'/gm)].map(m => ({ key: m[1], name: m[2], help: HELP[m[1]] ?? '', section: sectionOf(m[1]), sub: subOf(m[1]), needs: null })).filter(p => !HIDDEN_PAGES.includes(p.key));
const keys = new Set(pages.map(p => p.key));
const top = (q: string) => find(q, pages).slice(0, 3).map(h => h.kind === 'task' ? 'task:' + h.task.id : h.page.key);

test('every page has a name, a section, a sub-section and a line of help', () => {
  assert.ok(pages.length > 190); assert.deepEqual(pages.filter(p => !p.help || !p.sub || p.section === 'Other').map(p => p.key), []);
});
test('two pages never share a name', () => { const n = pages.map(p => p.name); assert.deepEqual(n.filter((x, i) => n.indexOf(x) !== i), []); });
test('tasks, popular pages and extra words only name pages that exist', () => {
  for (const t of TASKS) for (const [k] of t.steps) assert.ok(keys.has(k), `${t.id}: ${k}`);
  for (const k of [...POPULAR, ...Object.keys(WORDS)]) assert.ok(keys.has(k), k);
  assert.equal(new Set(TASKS.map(t => t.id)).size, TASKS.length);
});
test('everyday words find the page', () => {
  for (const [q, want] of [['refund', 'refunds'], ['refnd', 'refunds'], ['ban someone', 'users'], ['gst', 'taxdesk'], ['razorpay', 'paymethods'], ['who changed', 'audit'], ['payouts', 'payouts'], ['new city', 'placelaunch'], ['tuition', 'learnroute'], ['cannot sign in', 'task:signin'], ['daily', 'task:daily']]) assert.ok(top(q).includes(want), `${q} -> ${top(q)}`);
  assert.deepEqual(find('   ', pages), []); assert.deepEqual(find('zzqqxx', pages), []);
});
test('every state has its own address', () => {
  assert.deepEqual(readPlace('#/wayfinder/refunds'), { view: 'route', page: 'refunds', task: null, step: 1 });
  assert.deepEqual(readPlace(taskLink('refund', 2)), { view: 'route', page: 'refunds', task: 'refund', step: 2 });
  assert.equal(readPlace('#/wayfinder?task=refund&step=99').step, 3); assert.equal(readPlace('#/wayfinder?view=tasks').view, 'tasks'); assert.equal(readPlace('#/wayfinder?view=x').view, 'route');
});
test('directions are plain text, and daily ticks clear the next day', () => {
  assert.match(asText(pages.find(p => p.key === 'refunds')!, 'https://x/#/refunds'), /1\. .*06 Finance.*\n2\. .*Payouts, refunds and disputes.*\n3\. Press "Refunds"/);
  const m = new Map<string, string>(); const s = { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => { m.set(k, v); } };
  saveTicks(s, 'daily', ['health'], new Date(2026, 11, 23)); assert.deepEqual(readTicks(s, 'daily', new Date(2026, 11, 23)), ['health']); assert.deepEqual(readTicks(s, 'daily', new Date(2026, 11, 24)), []);
});
test('the page reads its place from the address on every draw (a copy once stayed on the page before)', () => {
  const src = readFileSync(new URL('../src/pages/Wayfinder.tsx', import.meta.url), 'utf8'); assert.match(src, /readPlace\(useSyncExternalStore\(onHash, \(\) => location\.hash\)\)/);
});
test('a page asks for a permission in the form the server sends (area.read), or nobody could open it', () => {
  const i = app.indexOf('const PAGE_PERM'); const rows = [...app.slice(i, app.indexOf('\n};', i)).matchAll(/^  ([a-z0-9]+): '([^']+)'/gm)]; assert.ok(rows.length > 50);
  assert.deepEqual(rows.filter(m => m[2].split('|').some(x => !x.includes('.'))).map(m => m[1]), []);
});
