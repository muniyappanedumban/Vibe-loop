import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { looksDown, readStatus, remember, remembered } from '../src/statusModel.ts';

const mem = () => { const m = new Map<string, string>(); return { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v), removeItem: (k: string) => void m.delete(k) }; };
test('the switch is remembered only while the server says true', () => {
  const s = mem(); assert.equal(remembered(s), false);
  remember({ statusPage: true }, s); assert.equal(remembered(s), true);
  remember(null, s); assert.equal(remembered(s), true);      // no answer: the last one stays
  remember({ statusPage: false }, s); assert.equal(remembered(s), false);
});
test('busy or resting answers; the status answer is checked', () => {
  assert.ok(looksDown(503) && looksDown(502) && !looksDown(500) && !looksDown(undefined));
  const r = readStatus({ overall: 'degraded', parts: { api: 'operational', media: 'degraded', secret: 'outage' }, notices: [{ title: 'Slow photos', level: 'degraded' }, null], checkedAt: 5 });
  assert.deepEqual(r?.parts, { api: 'operational', media: 'degraded' }); assert.equal(r?.notices.length, 1);
  assert.equal(readStatus({ overall: 'odd', parts: {} }), null); assert.equal(readStatus(null), null);
});
test('the page opens before the sign-in, while the switch is on', () => {
  const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8');
  assert.ok(app.indexOf("route === '/status'") > 0 && app.indexOf("route === '/status'") < app.indexOf('<SignIn />'));
});
