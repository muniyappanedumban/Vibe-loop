// UX gap 38 (owner, 26 Dec): dates, times and numbers go through src/lib/locale (Indian grouping, India time). indiaFormats checks that none
// uses the phone's own language; this checks that the places still calling toLocale* / Intl themselves only get fewer.
// scripts/check-locale-calls.mjs lists them; moved one to lib/locale? Run `node scripts/check-locale-calls.mjs --baseline`.
import { test } from 'node:test'; import assert from 'node:assert/strict';
// @ts-ignore plain .mjs helper
import { scan, scanSource, baseline } from '../scripts/check-locale-calls.mjs';

test('the check finds raw calls and leaves the lib/locale helpers alone', () => {
  assert.deepEqual(scanSource("const a = n.toLocaleString('en-IN');\nconst b = new Date(t).toLocaleDateString('en-IN', { day: 'numeric' });\nconst c = d.toLocaleTimeString('en-IN');"), [1, 2, 3]);
  assert.deepEqual(scanSource("const f = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' });\nconst g = Intl.DateTimeFormat('en-IN');"), [1, 2]);
  assert.deepEqual(scanSource("const a = num(n);\nconst b = date(t, { day: 'numeric' });\nconst c = dateTime(t); // was toLocaleString"), []);
});
test('no file calls toLocale* or Intl itself more often than its baseline, and no new file does', () => {
  const base = baseline(); const now: Record<string, number[]> = scan(); const over: string[] = [];
  for (const [f, lines] of Object.entries(now)) if (lines.length > (base.files[f] ?? 0)) over.push(`${f}: ${lines.length} > ${base.files[f] ?? 0} (line ${lines.join(', ')})`);
  assert.deepEqual(over, [], 'use num, inr, date, clockTime, dateTime or ist from src/lib/locale');
  assert.ok(Object.values(now).flat().length <= base.total);
});
