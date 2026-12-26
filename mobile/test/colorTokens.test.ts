// L1772 developer tools: theme token validator + unused token report for the colour tokens (C).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from "node:path";
import { fileURLToPath } from "node:url";
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const __dirname = path.dirname(fileURLToPath(import.meta.url));

const src = __RFS(path.join(__dirname, '../src/theme/tokens.ts'), 'utf8');
const body = src.slice(src.indexOf('export const C = {'), src.indexOf('\n};', src.indexOf('export const C = {')));
const tokens = [...body.matchAll(/^\s+(\w+): '([^']+)'/gm)].map(m => [m[1], m[2]] as const);
const COLOUR = /^(#[0-9A-Fa-f]{3,4}|#[0-9A-Fa-f]{6}|#[0-9A-Fa-f]{8}|rgba?\([\d\s.,%]+\)|transparent)$/;

test('every colour token is a colour React Native can draw', () => {
  assert.ok(tokens.length > 10);
  const bad = tokens.filter(([, v]) => !COLOUR.test(v)); assert.deepEqual(bad, []);
});
test('unused colour tokens are reported; more than half unused fails', () => {
  const files: string[] = []; const walk = (d: string) => fs.readdirSync(d, { withFileTypes: true }).forEach(e => { const p = path.join(d, e.name); e.isDirectory() ? walk(p) : /\.tsx?$/.test(e.name) && files.push(p); });
  walk(path.join(__dirname, '../src')); files.push(path.join(__dirname, '../App.tsx'));
  const all = files.map(f => __RFS(f, 'utf8')).join('\n');
  const unused = tokens.map(([k]) => k).filter(k => !new RegExp(`\\bC\\.${k}\\b|['"]${k}['"]|\\b${k}:`).test(all.replace(body, '')));
  if (unused.length) console.log('unused colour tokens:', unused.join(', '));
  assert.ok(unused.length <= tokens.length / 2, unused.join(', '));      // a report, not a gate: half unused would mean the theme broke
});
