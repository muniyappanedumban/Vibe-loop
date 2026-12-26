// India-only (task/214 restack): every date or time the admin shows is in India time. A date formatted without Asia/Kolkata would show
// the staff member's own clock (or UTC on a server-rendered shot) and disagree with the IST day the money books use.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';

const files = (d: string): string[] => readdirSync(d, { withFileTypes: true }).flatMap(e => e.isDirectory() ? files(join(d, e.name)) : /\.tsx?$/.test(e.name) ? [join(d, e.name)] : []);

test('every date the admin formats is India time', () => {
  const bad: string[] = [];
  for (const f of files('src')) { const text = readFileSync(f, 'utf8'), named = /const IST = 'Asia\/Kolkata'/.test(text); text.split('\n').forEach((l, i) => {      // named: lib/locale.ts writes timeZone: IST
    const date = /new Date\(.*\)\.toLocale(Date|Time)?String\(/.test(l) || /\.toLocale(Date|Time)String\(/.test(l) || /Intl\.DateTimeFormat\(/.test(l);
    if (date && !/Asia\/Kolkata/.test(l) && !(named && /timeZone: IST\b/.test(l))) bad.push(`${f}:${i + 1} (date not in India time)`);
    if (/\.toLocaleString\(\s*(\)|undefined)/.test(l)) bad.push(`${f}:${i + 1} (number or date in the device's locale, not en-IN)`);   // vibeloop3 LOW
  }); }
  assert.deepEqual(bad, []);
});
