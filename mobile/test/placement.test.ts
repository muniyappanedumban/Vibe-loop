// R187: the app's placement rule gives the same numbers as the server's (backend/app/placement.py), case for case.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { place, toCustom, ANCHORS } from '../src/lib/placement.ts';

const cases = JSON.parse(readFileSync(new URL('../../backend/tests/fixtures/placement_cases.json', import.meta.url), 'utf8'));

test('every shared case lands on the same pixels as the server computes', () => {
  assert.ok(cases.length >= 30);
  for (const c of cases) {
    const got = place(c.layer, c.W, c.H, c.aspect);
    for (const k of ['cx', 'cy', 'w', 'h', 'rot']) assert.ok(Math.abs(got[k as keyof typeof got] - c.want[k]) <= 0.001, `${JSON.stringify(c.layer)} ${c.W}x${c.H} ${k}: ${got[k as keyof typeof got]} vs ${c.want[k]}`);
  }
});

test('all nine anchors keep the box inside the safe area; a drag keeps the centre where it was seen', () => {
  for (const a of ANCHORS) {
    const p = place({ anchor: a, size: 0.2 }, 1080, 1920, 0.5);
    assert.ok(p.cx - p.w / 2 >= 54 - 0.001 && p.cx + p.w / 2 <= 1080 - 54 + 0.001 && p.cy - p.h / 2 >= 54 - 0.001 && p.cy + p.h / 2 <= 1920 - 54 + 0.001, a);
  }
  const p = place({ anchor: 'br', size: 0.2 }, 1080, 1920, 0.5);
  assert.deepEqual(place(toCustom(p, 1080, 1920) as any, 1080, 1920, 0.5).cx, p.cx);
});
