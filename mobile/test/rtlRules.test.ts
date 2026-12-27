// U22 (26 Dec): what turns round in Urdu, Kashmiri and Sindhi when the mirrored layout is on (features.rtlLayout, OFF).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readdirSync, readFileSync } from 'node:fs';
import { arrows, fromStart, startSide, toStart, turnIn } from '../src/lib/rtlRules.ts';

test('an arrow between two places points the way the words run', () => {
  assert.equal(arrows('Salem → Hosur'), 'Salem → Hosur'); assert.equal(arrows('சேலம் → ஓசூர்'), 'சேலம் → ஓசூர்');
  assert.equal(arrows('کراچی → لاہور'), 'کراچی ← لاہور'); assert.equal(arrows('← واپس'), '→ واپس');
  assert.equal(arrows('12 → 15'), '12 → 15'); assert.equal(arrows('سلام'), 'سلام'); assert.equal(arrows(''), '');
});
test('a flipped arrow turned up or down turns the other way', () => {
  assert.equal(turnIn('90deg', true), '-90deg'); assert.equal(turnIn('-90deg', true), '90deg'); assert.equal(turnIn('0deg', true), '0deg');
  assert.equal(turnIn('90deg', false), '90deg');
});
test('a tap where reading starts goes one back, on either side', () => {
  assert.equal(startSide(40, 400, false), true); assert.equal(startSide(380, 400, false), false);
  assert.equal(startSide(40, 400, true), false); assert.equal(startSide(380, 400, true), true); assert.equal(startSide(undefined, 400, true), false);
});
test('a sideways row counts from its first item, and scrolls back to the same place', () => {
  assert.equal(fromStart(-390, 390, 1170, true, true), 390); assert.equal(fromStart(780, 390, 1170, true, false), 0); assert.equal(fromStart(0, 390, 1170, true, false), 780); assert.equal(fromStart(390, 390, 1170, false, true), 390);
  for (const rtl of [true, false]) for (const web of [true, false]) for (const page of [0, 1, 2]) assert.equal(fromStart(toStart(page * 390, 390, 1170, rtl, web), 390, 1170, rtl, web), page * 390);
});
const root = new URL('../src/', import.meta.url).pathname;
const files = (readdirSync(root, { recursive: true }) as string[]).filter(f => /\.tsx$/.test(f)).map(f => [f, readFileSync(root + f, 'utf8')] as const);
test('every arrow icon a screen turns goes through turn(), and a bar that is dragged keeps one direction', () => {
  const bad: string[] = [];
  for (const [f, s] of files) s.split('\n').forEach((l, i) => { if (/rotate: (?!turn\()[^}]*90deg[^}]*\}\] \}\}><(?:Chat)?Icon name="(?:chevron|back)"/.test(l)) bad.push(`${f}:${i + 1}`); });
  assert.deepEqual(bad, []);
  const at = (f: string) => files.find(x => x[0] === f)![1];
  for (const f of ['components/LevelBar.tsx', 'components/SeekBar.tsx', 'components/SlideBar.tsx', 'components/engines/VoiceWave.tsx', 'components/engines/SpeedLine.tsx', 'components/engines/StoryParts.tsx']) assert.match(at(f), /direction: 'ltr'/, f);
  assert.match(at('chat/ChatIcon.tsx'), /DIRECTIONAL\.has\(name\) && rtl \?/); assert.match(at('components/Icon.tsx'), /DIRECTIONAL\.has\(name\) && rtl \?/);
});

test('a title that has not come yet gives an empty text, not an error', () => {
  assert.equal(arrows(undefined as unknown as string), ''); assert.equal(arrows(null as unknown as string), '');
});
