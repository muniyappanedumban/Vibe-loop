import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { nameSwitches, plainChoice, plainHelp, plainLabel } from '../src/plainWords.ts';

const src = readFileSync(new URL('../src/pages/UserAppSettings.tsx', import.meta.url), 'utf8');

test('setting notes lose ticket numbers, file names and switch keys', () => {
  nameSwitches([{ id: 'routeStory', name: 'Trip story maker' }]);
  assert.equal(plainHelp('R164: how far back'), 'How far back');
  assert.equal("Longest 'Full video'", plainHelp("vlq #378: longest 'Full video'"));
  assert.equal(plainHelp('features.routeStory (owner 21 Dec).'), 'Works while the switch “Trip story maker” is on.');
  assert.equal(plainHelp('features.trialVideo. After it, the author decides; nothing is shared by itself.'), 'After it, the author decides; nothing is shared by itself.');
  assert.equal(plainHelp('R96: was MAX_PINS'), '');
  assert.equal(plainHelp('Longest timer a Blink may use.'), 'Longest timer a Blink may use.');
});

test('setting names are written out', () => {
  assert.equal(plainLabel('Video min length (s)'), 'Video min length (seconds)');
  assert.equal(plainLabel('Rate: comment per person per 10 min'), 'Comments: the most for one person in 10 minutes');
  assert.equal(plainLabel('Rate: comment per IP per 10 min'), 'Comments: the most from one network in 10 minutes');
  assert.equal(plainLabel('Hush: creatorGrowth section'), 'Creator growth: shown in Hush');
  assert.equal(plainLabel('@mentions'), '@mentions');
  assert.equal(plainChoice('waterTap'), 'Water tap'); assert.equal(plainChoice(24), '24');
});

test('setting rows show the plain name, not the code path', () => {
  assert.ok(!src.includes('<code>{s.path}</code>')); assert.ok(src.includes('plainLabel(s.label, s.path)'));
});
