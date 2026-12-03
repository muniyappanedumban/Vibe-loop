// A row made from a list of chips goes on to a second line on a narrow phone or with large text, instead of running off the screen.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const FILES = ['chat/screens/PrivacyCheckup', 'components/BlinkStickers', 'components/StepUpHost', 'screens/AccountMode', 'screens/Compare', 'screens/FeedPrefs', 'screens/GetStarted', 'screens/JoinClips', 'screens/LiveRoom', 'screens/MemeMaker',
  'screens/MyTrust', 'screens/Orbit', 'screens/Payouts', 'screens/Premieres', 'screens/Studio', 'screens/StudioFx', 'screens/SupportTickets', 'screens/extras/B9', 'screens/extras/B11'];
test('a row of chips can go on to a second line', () => {
  let rows = 0;
  for (const f of FILES) for (const m of readFileSync(new URL(`../src/${f}.tsx`, import.meta.url), 'utf8').matchAll(/<View style=\{\{([^{}]*flexDirection: 'row'[^{}]*)\}\}>\{[^<\n]*\.map\([^<\n]*=> <(?:Chip|CChip)\b/g)) { rows++; assert.match(m[1], /flexWrap: 'wrap'/, f); }
  assert.ok(rows >= 20, String(rows));
});
