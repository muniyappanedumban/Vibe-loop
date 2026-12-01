// India-only (task/214 restack): every date or time the admin shows is in India time. A date formatted without Asia/Kolkata would show
// the staff member's own clock (or UTC on a server-rendered shot) and disagree with the IST day the money books use.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';

const files = (d: string): string[] => readdirSync(d, { withFileTypes: true }).flatMap(e => e.isDirectory() ? files(join(d, e.name)) : /\.tsx?$/.test(e.name) ? [join(d, e.name)] : []);

test('every date the admin formats is India time', () => {
  const bad: string[] = [];
  for (const f of files('src')) readFileSync(f, 'utf8').split('\n').forEach((l, i) => {
    if (/new Date\([^)]*\)\.toLocale(Date|Time)?String\(/.test(l) && !/Asia\/Kolkata/.test(l)) bad.push(`${f}:${i + 1}`);
  });
  assert.deepEqual(bad, []);
});
