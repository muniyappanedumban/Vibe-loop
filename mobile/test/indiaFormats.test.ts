// R44 #11 India-only: every date in the app goes through lib/locale (en-IN), every phone input is PhoneField (+91).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const walk = (d: string): string[] => fs.readdirSync(d, { withFileTypes: true }).flatMap(e => e.isDirectory() ? walk(path.join(d, e.name)) : /\.tsx?$/.test(e.name) ? [path.join(d, e.name)] : []);
const files = walk(path.join(import.meta.dirname, '..', 'src'));
test('no date is formatted with the device default locale', () => {
  const bad = files.flatMap(f => __RFS(f, 'utf8').split('\n').map((l, i) => [f, i + 1, l] as const)).filter(([f, , l]) => /\.(toLocaleDateString|toLocaleString|toLocaleTimeString)\((undefined\b[^)]*)?\)/.test(l) || /Intl\.DateTimeFormat\((undefined\b[^)]*)?\)/.test(l) || (/\.toDateString\(\)/.test(l) && !/toDateString\(\) ===/.test(l)));
  assert.deepEqual(bad.map(([f, n]) => `${path.basename(f)}:${n}`), []);
});
test('dates show in India time', async () => {
  const { date, dateTime } = await import('../src/lib/locale.ts'); const t = Date.UTC(2026, 0, 1, 20, 0);   // 1 Jan 20:00 UTC = 2 Jan 01:30 IST
  assert.match(date(t), /^2 Jan 2026$/); assert.match(dateTime(t), /^2 Jan,? 01:30/i);
});
test('one stored phone form, the same as the web', async () => {
  const { storedPhone } = await import('../src/lib/locale.ts');
  assert.equal(storedPhone('98765 43210'), '+919876543210'); assert.equal(storedPhone('+91 98765-43210'), '+919876543210'); assert.equal(storedPhone(''), ''); assert.equal(storedPhone('12345'), null);
});
test('every phone input is the +91 PhoneField', () => {
  const bad = files.filter(f => !f.endsWith('PhoneField.tsx') && /keyboardType=["']phone-pad["']/.test(__RFS(f, 'utf8')));
  assert.deepEqual(bad.map(f => path.basename(f)), []);
});
