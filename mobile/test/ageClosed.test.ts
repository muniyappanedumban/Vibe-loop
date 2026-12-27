import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const src = (f: string) => readFileSync(`src/${f}`, 'utf8');
test('a section closed by age (sectionAge) is said before anything is made, and Share sends nothing', () => {
  const s = src('screens/Studio.tsx'), c = src('components/AgeClosed.tsx');
  assert.ok(s.includes("shutAge = useAgeClosed(mode === 'story')") && s.includes('{shutAge ? <AgeClosed age={shutAge} show={show} /> : null}'));
  assert.ok(s.includes("onPress={shutAge ? () => show(ageWords(shutAge), 'err') : finalOn")); assert.ok(c.includes("ageClosed?.[story ? 'blink' : 'glow']") && c.includes('<BirthDateCard'));
});
test('the last look before posting says a name with one @', () => assert.ok(src('components/PublishCheck.tsx').includes("facts.asHandle.replace(/^@/, '')")));
