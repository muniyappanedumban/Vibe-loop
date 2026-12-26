import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { contrast, mixHex } from '../src/looksModel.ts';
import { applySkyline } from '../src/skyline.ts';
const css = readFileSync(new URL('../src/newlook.css', import.meta.url), 'utf8');
const block = (head: string) => { const i = css.indexOf(head + '{'); assert.ok(i >= 0, head); return css.slice(i, css.indexOf('}', i)); };
const hex = (b: string, k: string) => { const m = new RegExp(`--${k}:(#[0-9a-f]{6})`).exec(b); assert.ok(m, k); return m![1]; };
test('off unless the switch is exactly true and the site has a look', () => {
  const set = (f: object) => { const r = { dataset: {} as DOMStringMap }; applySkyline({ features: f as Record<string, unknown> }, r, ''); return r.dataset.newlook; };
  assert.equal(set({ skyline: true }), undefined); assert.equal(set({ skyline: true, 'adworks.ringLook': 'true' }), undefined); assert.equal(set({ 'adworks.ringLook': true }), undefined); assert.equal(set({ skyline: true, 'adworks.ringLook': true }), 'on');
});
test('every word can be read, light and dark', () => {
  for (const b of [block(':root[data-newlook]'), block(':root[data-newlook][data-skyline="dark"]')]) {
    const bg = hex(b, 'bg'), card = hex(b, 'surface'), brand = hex(b, 'brand');
    for (const k of ['text', 'muted', 'brand', 'ok', 'warn', 'bad']) for (const g of [bg, card]) assert.ok(contrast(hex(b, k), g) >= 4.5, `${k} on ${g} ${contrast(hex(b, k), g).toFixed(2)}`);
    assert.ok(contrast(hex(b, 'brand-ink'), brand) >= 4.5); assert.ok(contrast(brand, mixHex(card, brand, 0.14)) >= 4.5);
  }
});
test('auto in the dark is the dark look', () => assert.equal(block(':root[data-newlook][data-skyline="auto"]').split('{')[1], block(':root[data-newlook][data-skyline="dark"]').split('{')[1]));
