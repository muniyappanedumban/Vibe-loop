// An empty page says what to do next, and only while the page it leads to is open (owner's text, 26 Dec: "clear next actions when no data exists").
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { registerHooks } from 'node:module'; import { readFileSync, readdirSync, statSync } from 'node:fs'; import { join } from 'node:path';
const js = (s: string) => 'data:text/javascript,' + encodeURIComponent(s);
registerHooks({ resolve: (s, c, next) => { const from = c.parentURL?.endsWith('/lib/nextStep.ts');
  if (from && s === './config') return { url: js('export const useConfig = { getState: () => ({ cfg: { features: globalThis.features } }) };'), shortCircuit: true };
  if (from && s === './guard') return { url: js('export const goTo = (r, p) => globalThis.went.push([r, p]);'), shortCircuit: true };
  return next(s, c); } });
const g = globalThis as any; g.went = []; g.features = {};
const { nextStep } = await import('../src/lib/nextStep.ts');
const walk = (d: string): string[] => readdirSync(d).flatMap(n => { const p = join(d, n); return statSync(p).isDirectory() ? walk(p) : p.endsWith('.tsx') ? [p] : []; });
const src = (p: string) => readFileSync('src/' + p, 'utf8');

test('the button opens the page', () => { const s = nextStep({ route: 'NewPost', params: { a: 1 }, title: 'Make a post' }); assert.equal(s.action, 'Make a post'); s.onAction!(); assert.deepEqual(g.went, [['NewPost', { a: 1 }]]); });
test('a page that is switched off gets no button', () => {
  g.features = { shop: false }; assert.deepEqual(nextStep({ route: 'ShopGifts', title: 'Gift cards' }), {});
  g.features = { shop: true, shopGifts: true }; assert.equal(nextStep({ route: 'ShopGifts', title: 'Gift cards' }).action, 'Gift cards'); });
test('the button is there only when the list is truly empty: never while it loads or after it failed', () => {
  const ui = src('components/UI.tsx'); const at = ui.indexOf('export function LoadState'); const body = ui.slice(at, ui.indexOf('\nexport ', at + 10));
  assert.match(body, /const next = empty && action && onAction \?/); assert.equal(body.split('{next}').length - 1, 2, 'both looks');
  for (const part of body.split('{next}').slice(0, -1)) { const l = part.slice(part.lastIndexOf('\n')); assert.match(l + part.slice(-700), /empty/); assert.doesNotMatch(l, /onRetry|ActivityIndicator/); }
});
test('many empty pages have one', () => {
  const uses = walk('src').flatMap(f => readFileSync(f, 'utf8').split('\n').filter(l => /nextStep\(\{ route: /.test(l))); assert.ok(uses.length >= 25, String(uses.length));
});
