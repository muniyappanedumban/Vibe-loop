// R192 RJI AI admin page: every save sends the body as an object (api() stringifies it once; a string would reach the server quoted and fail
// with 422), every address it calls is one the server has, and the Plans tab is gated by the finance permission.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const page = readFileSync(new URL('../src/pages/RjiAi.tsx', import.meta.url), 'utf8');
const py = ['rji_ai', 'rji_plans', 'rji_models', 'rji_voice', 'rji_auto', 'rji_shield', 'rji_phone', 'rji_admin', 'rji_editor', 'rji_studio', 'rji_content', 'rji_support', 'rji_match', 'rji_agent', 'rji_vision'].map(f => readFileSync(new URL(`../../backend/app/${f}.py`, import.meta.url), 'utf8')).join('\n');
const routes = new Set([...py.matchAll(/@\w+\.(get|post|put|delete)\("(\/admin\/rji\/[^"]+)"/g)].map(m => `${m[1]} ${m[2].replace(/\{\w+\}/g, '*')}`));

test('RJI AI page: saves send objects, never a JSON string', () => {
  assert.equal((page.match(/body: JSON\.stringify/g) ?? []).length, 0);
  assert.ok((page.match(/method: 'PUT', body: \{|method: 'PUT', body: patch/g) ?? []).length >= 4);
});
test('RJI AI page: every address is one the server has', () => {
  assert.ok(routes.size >= 9);
  for (const m of page.matchAll(/api<[^>]*>?\(`?'?(\/admin\/rji\/[a-z/-]+)/g)) {
    const path = m[1].replace(/\/$/, '');
    assert.ok([...routes].some(r => r.endsWith(' ' + path) || r.endsWith(' ' + path + '/*')), path);
  }
});
test('RJI AI page: the Plans tab needs finance.read', () => {
  assert.ok(page.includes("includes('finance.read')") && page.includes("!fin && <Card title=\"Plans and prices\""));
});
