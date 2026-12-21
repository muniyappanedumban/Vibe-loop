// 22 Dec (vibeloop8): the Shop, Vibe Store, Lift and home-service part screens (MoreParts.tsx, NextShop.tsx, TravelMore.tsx).
// Each exported part reads its own switch and draws nothing while it is off (no empty boxes), and every switch it reads is a real server switch.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const FILES = ['../src/shop/MoreParts.tsx', '../src/shop/NextShop.tsx', '../src/components/TravelMore.tsx'];
const lines = JSON.parse(readFileSync(new URL('../../backend/app/data/switch_lines.json', import.meta.url), 'utf8')) as Record<string, unknown>;
const parts = (src: string) => src.split(/\nexport function /).slice(1).map(b => ({ name: b.slice(0, b.indexOf('(')), body: b }));

for (const f of FILES) {
  const src = readFileSync(new URL(f, import.meta.url), 'utf8');
  test(`${f}: every part has a switch and hides when off`, () => {
    for (const p of parts(src)) {
      const keys = [...p.body.matchAll(/use(?:Switch|TravelOn)\('(\w+)'/g)].map(m => m[1]);
      assert.ok(keys.length, `${p.name} reads no switch`);
      assert.ok(/return null/.test(p.body), `${p.name} never hides`);
    }
  });
  test(`${f}: every switch it reads is a server switch with a plain line`, () => {
    const keys = [...src.matchAll(/use(?:Switch|TravelOn)\('(\w+)'/g)].map(m => m[1]);
    const missing = [...new Set(keys)].filter(k => !(k in lines));
    assert.deepEqual(missing, []);
  });
}
