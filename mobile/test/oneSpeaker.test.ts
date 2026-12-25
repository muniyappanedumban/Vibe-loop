// Owner, 26 Dec 2026: the mute icons of the videos. One speaker for the whole app (components/SpeakerBtn): the same icons, 44 px to press, "Mute" / "Unmute", the choice kept for the next video.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
const SRC = join(import.meta.dirname, '..', 'src');
const walk = (d: string): string[] => readdirSync(d, { withFileTypes: true }).flatMap(e => e.isDirectory() ? walk(join(d, e.name)) : /\.tsx?$/.test(e.name) ? [join(d, e.name)] : []);
const files = walk(SRC).map(f => [f.slice(SRC.length + 1), readFileSync(f, 'utf8')] as const); const src = (f: string) => files.find(x => x[0] === f)![1];

test('nobody draws a second speaker, and no other words for it', () => {
  assert.deepEqual(files.filter(([, s]) => s.includes('L12 5.5v13l-4.5-4H4z')).map(x => x[0]).sort(), ['chat/ChatIcon.tsx', 'components/SpeakerBtn.tsx']);
  for (const [f, s] of files) assert.doesNotMatch(s, /'Turn sound (on|off)'/, f);
});
test('it is 44 px to press, and the words are in the language packs', () => {
  const s = src('components/SpeakerBtn.tsx'); assert.match(s, /hit: \{ width: 44, height: 44,/); assert.match(s, /SpeakerBtn\.unmute', 'Unmute'\) : \$t\('app\.components\.SpeakerBtn\.mute', 'Mute'\)/);
  assert.match(s, /<Pressable onPress=\{onPress\}[^>]*accessibilityLabel=\{speakerWord\(muted\)\} style=\{\[x\.hit, style\]\}>/);
});
test('every full-screen player starts as last chosen, and a press is kept', () => {
  for (const f of ['components/InAppVideo.tsx', 'components/MediaPlayer.tsx', 'components/Tour.tsx', 'chat/media.tsx']) assert.match(src(f), /startsMuted\(/, f);
  assert.match(src('lib/sound.ts'), /startsMuted = \(soundOnDefault = true\) => muted \|\| !soundOnDefault/); assert.match(src('components/VideoControls.tsx'), /setFlickMuted\(m\)/); assert.match(src('components/MediaPlayer.tsx'), /setFlickMuted\(!s\.muted\)/);
});
test('where a page lays its own touch area over the video, the speaker lies above it', () => {
  // the clip's own speaker lay under "next story": a tap on it went on to the next one
  for (const [f, touch] of [['screens/Social.tsx', 'app.screens.Social.next_blink'], ['screens/Chains.tsx', 'app.screens.Social.next_blink'], ['components/Sponsored.tsx', 'app.components.Sponsored.next_page']]) {
    const s = src(f); const a = s.indexOf(touch), b = s.indexOf('<KeptSpeaker', a); assert.ok(a > 0 && b > a, f); assert.match(s, /sound ownSpeaker=\{false\}/, f); }
});
test('a video with sound that plays by itself on a page can be heard and silenced', () => {
  for (const f of ['screens/Micro.tsx', 'screens/HeldComments.tsx', 'components/PromoSlot.tsx', 'components/PromoLooks.tsx', 'components/ElevenFeed.tsx', 'shop/Banners.tsx', 'components/AdCards.tsx']) for (const m of src(f).matchAll(/<VideoClip [^\n]*?\/>/g)) assert.match(m[0], /localSound/, f);
  assert.match(src('chat/screens/Mood.tsx'), /<VideoClip [^\n]*sound seek ctlTop/); assert.match(src('chat/screens/OldMoods.tsx'), /<VideoClip [^\n]*sound seek ctlTop/); assert.match(src('chat/media.tsx'), /on && !bad \? <SpeakerBtn/);
});
test('a shop banner starts without sound, a Zap with it; a video that does not start by itself has a play button', () => {
  const v = src('components/VideoClip.tsx'); assert.match(v, /setOnceMuted\] = useState\(once && !sound && fixedMuted\)/); assert.match(v, /\{!autoPlay && active \? <Pressable onPress=\{\(\) => setTapped\(true\)\}/); assert.match(v, /const autoPlay = tapped \|\| \(autoPlayAsked && \(sw\.autoplay \|\| once\)\)/);
});
test('the microphone of a call has its own icon: a loudspeaker there said the wrong thing', () => {
  for (const f of ['chat/screens/Parity.tsx', 'chat/screens/GroupCall.tsx', 'chat/CallParts.tsx', 'chat/CallPeople.tsx']) { assert.match(src(f), /'micOff' : 'mic'/, f); assert.doesNotMatch(src(f), /icon="mute"|name="mute"/, f); }
  assert.match(src('chat/VoiceNote.tsx'), /name=\{st\.playing \? 'pause' : 'play'\}/);
});
