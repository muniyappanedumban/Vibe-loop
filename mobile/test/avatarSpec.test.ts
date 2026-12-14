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
