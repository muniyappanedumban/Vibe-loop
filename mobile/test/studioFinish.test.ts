import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const extras = readFileSync(new URL('../src/components/StudioExtras.tsx', import.meta.url), 'utf8');
const editor = readFileSync(new URL('../src/screens/StudioEditor.tsx', import.meta.url), 'utf8');

test('the finishing parts each sit behind their own switch and are sent only when chosen', () => {
  assert.match(extras, /const cuts = f\.studioCutSounds === true && part\('cutSounds'\), card = f\.studioEndCard === true && part\('endCard'\), all = f\.studioAllShapes === true && part\('allShapes'\), tongues = f\.studioAllLangs === true && part\('allLangs'\);/);
  assert.match(extras, /if \(!cuts && !card && !all && !tongues\) return null;/);
  assert.match(extras, /export const finishParts = \(v: Finish\) => \(\{ \.\.\.\(v\.cutSound \? \{ cutSound: v\.cutSound \} : \{\}\), \.\.\.\(v\.endCard \? \{ endCard: v\.endCard \} : \{\}\), \.\.\.\(v\.shapes\?\.length \? \{ shapes: v\.shapes \} : \{\}\), \.\.\.\(v\.langs\?\.length \? \{ langs: v\.langs\.slice\(0, LANGS_MOST\) \} : \{\}\) \}\);/);
  assert.match(editor, /\.\.\.\(test \? \{\} : finishParts\(fin\)\)/);      // a quick small look never carries them
  assert.match(extras, /SHAPES\.filter\(s => s\.key !== p\.shape\)/);      // the film's own shape is not offered twice
  assert.match(editor, /job\.more\?\.length \? <Text accessibilityLiveRegion="polite"/);
  assert.match(extras, /export const LANGS_MOST = 6;/); assert.match(extras, /\[\.\.\.said, k\]\.slice\(0, LANGS_MOST\)/);      // never more than six languages in one go
  assert.match(extras, /maxLength=\{40\}/); assert.match(extras, /maxLength=\{80\}/);
});
