// A row made from a list of chips goes on to a second line on a narrow phone or with large text, instead of running off the screen.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const FILES = ['chat/screens/PrivacyCheckup', 'components/BlinkStickers', 'components/UI', 'components/StepUpHost', 'screens/AccountMode', 'screens/Compare', 'screens/FeedPrefs', 'screens/GetStarted', 'screens/JoinClips', 'screens/LiveRoom', 'screens/MemeMaker',
  'screens/MyTrust', 'screens/Orbit', 'screens/Payouts', 'screens/Premieres', 'screens/Studio', 'screens/StudioFx', 'screens/SupportTickets', 'screens/extras/B9', 'screens/extras/B11'];
test('a row of chips can go on to a second line', () => {
  let rows = 0;
  for (const f of FILES) for (const m of __RFS(new URL(`../src/${f}.tsx`, import.meta.url), 'utf8').matchAll(/<View style=\{\{([^{}]*flexDirection: 'row'[^{}]*)\}\}>\{[^<\n]*\.map\([^<\n]*=> <(?:Chip|CChip)\b/g)) { rows++; assert.match(m[1], /flexWrap: 'wrap'/, f); }
  assert.ok(rows >= 20, String(rows));
});
// Beside a name in a list, buttons take at most 60% of the row, and 48% where there is an icon too: a long name keeps its room on a narrow phone.
test('several buttons on the right of a list row leave room for the name', () => {
  const n = { '60%': 0, '48%': 0 };
  for (const f of ['chat/screens/Parity', 'chat/screens/GroupInfo', 'screens/Extras', 'screens/extras/B3', 'screens/extras/B4', 'screens/extras/B5'])
    for (const k of ['60%', '48%'] as const) n[k] += __RFS(new URL(`../src/${f}.tsx`, import.meta.url), 'utf8').split(`flexWrap: 'wrap', justifyContent: 'flex-end', maxWidth: '${k}', gap: 6`).length - 1;
  assert.deepEqual(n, { '60%': 2, '48%': 5 });
});
test('designs, appearance and fonts are chips: a Segmented row cut the seven design names to one letter', () => {
  const at = (f: string) => __RFS(new URL(`../src/${f}.tsx`, import.meta.url), 'utf8');
  const dp = at('components/DesignPicker');      // chips (<Choices>), or the design cards that wrap two to a row with the whole name (joined-c1's picker): never a Segmented row
  assert.ok(/<Choices options=/.test(dp) || (/accessibilityRole="radiogroup"/.test(dp) && /flexWrap: 'wrap'/.test(dp) && /flexBasis: '46%'/.test(dp)), 'DesignPicker'); assert.doesNotMatch(dp, /<Segmented/); assert.doesNotMatch(dp, /numberOfLines=\{1\}/); const x = at('screens/Extras');      // a long design name wraps, never cut (vibeloop7)
  for (const o of ["opts()", "opts('social')", "opts('chat')", 'fontChoices(']) assert.ok(x.includes(`<Choices options={${o}`), o);
});
test('in Look & accessibility every switch shows its words, and the text sizes are chips (cut to "S…" at 320 px before)', () => {
  const x = __fs.readFileSync(new URL('../src/screens/Extras.tsx', import.meta.url), 'utf8');   // as written: the rule looks for $t(
  assert.match(x, /<Choices options=\{\[\{ key: 's', label: 'Small' \}/); assert.match(x, /<Row title=\{\$t\("app\.screens\.Extras\.high_contrast/); assert.match(x, /<SettingsSearchCard \/>/);
});

test('profile tabs: more than four names are chips, so none is cut short ("Pass…", "Tog…" seen 16 Dec)', () => {
  assert.match(__RFS(new URL('../src/components/ProfileTabs.tsx', import.meta.url), 'utf8'), /options\.length > 4 \? <View [^\n]*?><Choices /);
});
