// R44 #11 India-only: every date in the app goes through lib/locale (en-IN), every phone input is PhoneField (+91).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
const walk = (d: string): string[] => fs.readdirSync(d, { withFileTypes: true }).flatMap(e => e.isDirectory() ? walk(path.join(d, e.name)) : /\.tsx?$/.test(e.name) ? [path.join(d, e.name)] : []);
const files = walk(path.join(import.meta.dirname, '..', 'src'));
test('no date is formatted with the device default locale', () => {
  const bad = files.flatMap(f => fs.readFileSync(f, 'utf8').split('\n').map((l, i) => [f, i + 1, l] as const)).filter(([f, , l]) => /\.(toLocaleDateString|toLocaleString|toLocaleTimeString)\(\)/.test(l) || (/\.toDateString\(\)/.test(l) && !/toDateString\(\) ===/.test(l)));
  assert.deepEqual(bad.map(([f, n]) => `${path.basename(f)}:${n}`), []);
});
test('every phone input is the +91 PhoneField', () => {
  const bad = files.filter(f => !f.endsWith('PhoneField.tsx') && /keyboardType=["']phone-pad["']/.test(fs.readFileSync(f, 'utf8')));
  assert.deepEqual(bad.map(f => path.basename(f)), []);
});
