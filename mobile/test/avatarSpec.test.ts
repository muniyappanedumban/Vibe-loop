import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { BG, CHOICES, HAIR, SKIN, START, surprise } from '../src/lib/avatarSpec';
const server = readFileSync(new URL('../../backend/app/avatar_maker.py', import.meta.url), 'utf8');
test('the app offers exactly what the server draws', () => {
  for (const [k, xs] of Object.entries({ SKIN, HAIR, BG })) assert.match(server, new RegExp(`${k} = \\[${xs.map(x => `"${x}"`).join(', ')}\\]`));
  for (const [k, xs] of Object.entries(CHOICES)) for (const [v] of xs) assert.ok(server.includes(`"${v}"`), `${k} ${v}`);
  assert.ok(START.hair === 'short' && START.skin === 0);
});
test('surprise is always valid, also at the edges', () => {
  for (const r of [() => 0, () => 0.999999, () => Math.random()]) { const s = surprise(r); assert.ok(s.skin < SKIN.length && s.bg < BG.length && s.hairColour < HAIR.length); }
});
test('the screen is behind the strict switch', () => {
  const s = readFileSync(new URL('../src/components/AvatarMaker.tsx', import.meta.url), 'utf8');
  assert.match(s, /avatarMaker === true/);
});
test('3D people: the phone knows the same people as the server, each with its own words, and both switches must be on', () => {
  const ids = (t: string) => t.match(/\w+/g), file = readFileSync(new URL('../src/lib/avatarPeople.ts', import.meta.url), 'utf8');
  const server = ids(readFileSync(new URL('../../backend/app/user_app.py', import.meta.url), 'utf8').match(/AVATAR_PEOPLE = \[([^\]]+)\]/)![1])!, said = [...file.matchAll(/^    (\w+): \$t\(K \+ '\w+', '([^']+)'\),$/gm)];
  assert.deepEqual(ids(file.match(/PEOPLE = \[([^\]]+)\]/)![1]), server); assert.deepEqual(said.map(m => m[1]), server); assert.equal(new Set(said.map(m => m[2])).size, server.length);
  for (const [, , s] of said) { assert.ok(s.length > 15 && s.length < 110, s); assert.doesNotMatch(s, /hindu|muslim|sikh|christian|tamil|punjabi|north|south|hijab|\bman\b|\bwoman\b/i); }
  const s = readFileSync(new URL('../src/components/AvatarPeople.tsx', import.meta.url), 'utf8'); assert.match(s, /useSwitch\('avatarMaker'\), people = useSwitch\('avatarPeople'\), on = maker && people/); assert.match(s, /if \(!on\) return null/);
});
