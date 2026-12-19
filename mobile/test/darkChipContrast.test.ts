// Owner polish 19 Dec: in dark (and glass) mode, chip and badge words are readable: at least 4.5:1.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { contrast } from '../src/lib/contrast';
import { skyColors } from '../src/theme/skyline';
test('dark chips and badges reach 4.5:1 in Glow and Hush', () => {
  for (const m of ['glow', 'hush'] as const) for (const mode of ['dark'] as const) {
    const c = skyColors(m, mode);
    for (const [name, fg, bg] of [['chip', c.ink, c.surface2], ['chip icon', c.inkSoft, c.surface2], ['chosen chip / badge', c.onAccent, c.accent], ['badge on chosen chip', c.accent, c.onAccent], ['soft text', c.inkSoft, c.surface]] as const)
      assert.ok(contrast(fg, bg) >= 4.5, `${m} ${mode} ${name}: ${fg} on ${bg} = ${contrast(fg, bg).toFixed(2)}`);
  }
});
test('Hush red count badge: its number follows the ground (dark coral is light, white failed at 2.6:1)', async () => {
  const { readFileSync } = await import('node:fs'); const { inkOn } = await import('../src/lib/contrast');
  assert.ok(/badgeT: \{ color: inkOn\(CC\.coral\)/.test(readFileSync(new URL('../src/chat/ui.tsx', import.meta.url), 'utf8')));
  for (const coral of ['#C8421F', '#FF7A59']) assert.ok(contrast(inkOn(coral), coral) >= 4.5, coral);
});
