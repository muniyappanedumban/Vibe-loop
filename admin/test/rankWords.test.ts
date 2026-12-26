import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { WEIGHT, moved, wName } from '../src/rankWords';

const py = readFileSync(new URL('../../backend/app/ranking.py', import.meta.url), 'utf8');
const names = (from: string) => { const a = py.indexOf(from); const b = py.slice(a, py.indexOf('}', a)); return [...b.matchAll(/"([A-Za-z]+)": [0-9.]+/g)].map(m => m[1]); };

test('every number that orders the feed has plain words, and no word is left without a number', () => {
  const server = names('"weights": {'); assert.ok(server.length >= 20, String(server.length));
  assert.deepEqual([...new Set(server)].sort(), Object.keys(WEIGHT).sort());
});

test('the one-tap set names only numbers that exist', () => {
  const p = names('PRESETS = {"content": {'); assert.ok(p.includes('hook') && p.includes('taste'));
  assert.deepEqual(p.filter(k => !(k in WEIGHT)), []);
});

test('what was moved is said in words', () => {
  assert.equal(moved({ hook: 0, recency: 1 }, { hook: 1, recency: 1 }), 'Strong start 1'); assert.equal(moved({ hook: 0 }, { hook: 0 }), ''); assert.equal(wName('hook'), 'Strong start');
});
