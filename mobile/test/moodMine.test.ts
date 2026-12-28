// The person's own switch for the mood set (chatMoodSet, OFF): "Mood emoji", Hush settings > Chats. R-moodMine, 27 Dec.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
test('the switch is kept on this phone, on unless turned off, and closes useMoodSetOn only (effects, room moods and magic words keep their own switches)', () => {
  const s = src('lib/moodGates.ts'); assert.match(s, /useMoodMine = create<MoodMine>\(\)\(persist\(set => \(\{ show: true, setShow/);
  assert.match(s, /useMoodSetOn = \(side: MoodSide = 'hush'\) => \{ const on = useOn\('chatMoodSet', side\); const mine = useMoodMine\(x => x\.show\); return on && mine; \};/);
  assert.match(s, /useSendFxOn = \(side: MoodSide = 'hush'\) => useOn\('chatSendFx', side\);/);
  assert.match(s, /boxSync = \(s: \{ cfg: unknown \}\) => setMoodBox\(\(s\.cfg as any\)\?\.features\?\.chatMoodSet === true\)/, 'text boxes follow the admin only: plain emoji, never the code');
});
test('the row sits in Hush settings > Chats, only while the admin switch is on, and toggles the store', () => {
  const s = src('chat/screens/HushSettings.tsx'); assert.match(s, /moodAdmin = useConfig\(x => \(x\.cfg\.features as any\)\.chatMoodSet === true\)/);
  assert.match(s, /\{moodAdmin \? <CRow [^\n]*mood_set[^\n]*value=\{moodMine\} onChange=\{v => useMoodMine\.getState\(\)\.setShow\(v\)\}/);
});
