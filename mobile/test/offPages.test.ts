// A page that is switched off has one look (components/OffNote.tsx): why, and a way back. Never bare words under a title. Staff also read which switch it is; nobody else does.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { offKeys } from '../src/lib/offKeys.ts';
const root = new URL('../src/', import.meta.url), src = (f: string) => readFileSync(new URL(f, root), 'utf8');
const screens = ['screens/', 'chat/screens/'].flatMap(d => (readdirSync(new URL(d, root), { recursive: true }) as string[]).filter(f => f.endsWith('.tsx')).map(f => d + f));
test('only staff read the switch, and only the ones that are off', () => {
  const f = { rji: true, rjiStudio: false };
  assert.equal(offKeys({ staff: true, features: f }, ['rji', 'rjiStudio', 'rajiPictures']), 'rjiStudio, rajiPictures'); assert.equal(offKeys({ staff: true, features: f }, undefined, 'Copilot'), 'Copilot');
  for (const c of [{ features: f }, { staff: 'yes', features: f }, null, undefined]) assert.equal(offKeys(c, ['rjiStudio'], 'Copilot'), ''); assert.equal(offKeys({ staff: true, features: f }, ['rji']), '');
});
test('an off page is never bare words under a title', () => {
  const bare = /<C?Header (?:[^<>]|=>)*\/>(?:<Card>)?<Text style=\{(?:T|ct)\.\w+\}>\{(?:\$t|w)\((?:K \+ )?['"](?:[^'"]*[._])?(?:off|(?:turned|switched)_off\w*|not_on_yet)['"], (?:'[^']*'|"[^"]*")\)\}<\/Text>(?:<\/Card>)?<\/C?Screen>/;
  const later = ['screens/MakeCamera.tsx', 'screens/AppPin.tsx'];      // the camera is being rebuilt; the PIN page says that this phone can't do it, which is no switch
  assert.deepEqual(screens.filter(f => !later.includes(f) && bare.test(src(f))), []);
  for (const f of ['CreatorGrowth', 'VideoTimeline', 'Winners', 'RjiMore', 'BusinessMore', 'VibePulse']) assert.match(src(`screens/${f}.tsx`), /<OffNote /, f);
  for (const f of ['AdPictures', 'DesignMaker', 'StoryMaker', 'PhotoMaker', 'PlayerSettings', 'FaceTints', 'LensCamera', 'MyTrust', 'Privacy', 'RajiAsk']) assert.match(src(`screens/${f}.tsx`), / (?:of|page)=[{"]/, f);      // staff read which switch is off on these too
  assert.match(src('components/Gate.tsx'), /<OffNote of=/); assert.match(src('components/TravelOff.tsx'), /<OffNote /); assert.match(src('components/OffNote.tsx'), /nav\.goBack\(\)/);
});
