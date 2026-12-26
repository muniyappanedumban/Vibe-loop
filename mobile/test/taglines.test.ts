// 19 Dec taglines (features.taglines OFF) and the vl7 tour spots.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { pickLine } from '../src/lib/taglinePick';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (p: string) => __RFS(new URL('../src/' + p, import.meta.url), 'utf8');

test('rotate: first line, the day\'s line, or a new one each open', () => {
  const l = ['a', 'b', 'c'];
  assert.equal(pickLine(l, 'off', 7), 'a');
  assert.equal(pickLine(l, 'daily', 0, 86_400_000 * 4), 'b');
  assert.equal(pickLine(l, 'open', 5), 'c');
  assert.equal(pickLine([], 'off', 0), null);
});
test('the lines sit on the existing splash, sign-in, welcome, empty, About, invite and part headers', () => {
  for (const [f, s] of [['components/LaunchSplash.tsx', "useTaglines('splash')"], ['screens/SignIn.tsx', 'place="signin"'], ['screens/Onboarding.tsx', 'place={`welcome${n + 1}`}'],
    ['components/UI.tsx', 'place="empty"'], ['components/UI.tsx', 'place="loading"'], ['chat/screens/HushSettings.tsx', "useTaglines('about')"], ['screens/LoopInvite.tsx', "useTagline('invite')"],
    ['screens/Social.tsx', 'place="caughtup"'], ['components/UI.tsx', "useTagline('m.' +"], ['screens/SettingsSimple.tsx', "'/me/taglines'"]]) assert.ok(src(f).includes(s), `${f}: ${s}`);
});
test('vl7 tour spots are wrapped', () => {
  for (const [f, id] of [['screens/GamesHub.tsx', 'games.play'], ['screens/GamesHub.tsx', 'games.scores'], ['screens/extras/B12.tsx', 'pets.pet'], ['screens/PetCare.tsx', 'pets.care'],
    ['screens/Chains.tsx', 'party.watch'], ['screens/SettingsFinder.tsx', 'settings.find'], ['screens/System.tsx', 'settings.privacy']]) assert.ok(src(f).includes(`<TourSpot id="${id}">`), id);
});
