// The doors of older switches in the app (27 Dec): each is asked by its own name, and the thing behind it is drawn only when the answer is yes. Reads the source; what a part does stands in its own test.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { appsOn } from '../src/lib/shareApps.ts';
const src = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
const CHATS = 'src/chat/screens/Chats.tsx', SOCIAL = 'src/screens/Social.tsx', WEB = 'src/components/WebExtras.tsx', PAR = 'src/chat/screens/Parity.tsx';
// switch: where it is asked, then what must stand behind the answer
const DOORS: Record<string, [string, RegExp, RegExp?]> = {
  lowSignal: ['src/components/LightSignal.tsx', /LightSignalHost\(\) \{ return useSwitch\('lowSignal'\) \? <Host \/> : null/, /LightSignalCard\(\) \{ return useSwitch\('lowSignal'\) \? <Mine \/> : null/],
  moodWheel: ['src/components/MoodSearch.tsx', /wheel = useSwitch\('moodWheel'\)/, /return on && online\(\).*wheel=\{wheel && /],
  dayArc: [SOCIAL, /arc = useSwitch\('dayArc'\)/, /\{arc \? <DayArc [^>]*\/> : row\}/],
  buttonTips: ['src/components/ButtonTips.tsx', /const on = useSwitch\('buttonTips'\); return on && /, /const on = useSwitch\('buttonTips'\); return !on \? null/],
  poseCoach: ['App.tsx', /PoseCoach: needs\('poseCoach'/], knowIt: ['App.tsx', /KnowIt: needs\('knowIt'/], postQr: ['App.tsx', /PostQr: needs\('postQr'/], hushCatchUp: ['App.tsx', /HushCatchUp: needs\('hushCatchUp'/],
  copyText: ['src/screens/Micro.tsx', /copyOn = useSwitch\('copyText'\)/, /\{copyOn && c\.text/],
  faceTagNudge: ['src/screens/Studio.tsx', /faceNudgeOn = useSwitch\('faceTagNudge'\) && mentOn/, /setFaces\(faceNudgeOn && .* \? countFaces/],
  hopBack: ['src/components/ModuleSwitch.tsx', /feature\('hopBack'\) && !spotHidden\([^?]*\) \? lastSpot\[m\] : undefined/],
  chatBackup: ['src/chat/screens/ChatBackup.tsx', /const on = useFeature\('chatBackup'\)/, /if \(!on\) return <CScreen>/],
  chatCopy: [CHATS, /copyOn = useFlag\('chatCopy'\)/, /\{copyOn && !sel\.deleted && !keptPrivate\(c\)/],
  smartChips: [CHATS, /chipsOn = useFlag\('smartChips'\)/, /suggestOn\(chipsOn, prefs\.suggest\) \? smartReplies : \(\) => \[\]/],
  slashCommands: [CHATS, /slashOn = useFlag\('slashCommands'\)/, /if \(slashOn && txt\.trim\(\)\.startsWith\('\/'\)\)/],
  quickPolish: [CHATS, /polishOn = useFlag\('quickPolish'\)/, /polishOn && txt\.trim\(\)\.length > 3 \?/],
  phrasebook: [CHATS, /phraseOn = useFlag\('phrasebook'\)/, /\{ext && phraseOn && sel\.kind === 'text' \?/],
  chatMediaCard: [CHATS, /cleanMedia = useConfig\([^)]*as any\)\.chatMediaCard === true\)/, /colors=\{cleanMedia \? MEDIA_CARD/],
  chatWhoReacted: [CHATS, /whoOn = useConfig\([^)]*as any\)\.chatWhoReacted === true\)/, /<Pressable disabled=\{!whoOn\}/],
  webPopOut: [CHATS, /popOn = useFeature\('webPopOut'\) && Platform\.OS === 'web'/, /\{popOn \? <CChip/],
  webSplitView: [CHATS, /splitOn = useFeature\('webSplitView'\) && Platform\.OS === 'web'/, /\{splitOn && wide && side \? <View/],
  emojiSuggest: ['src/components/SuggestBar.tsx', /on = feature\('emojiSuggest'\)/, /if \(!on \|\| f\.open\) return \[\]/],
  feedLatest: [SOCIAL, /latestOn = useConfig\(c => c\.cfg\.features\.feedLatest === true\)/, /tabs = latestOn && tabs0\.includes\('Fresh'\) \?/],
  homeSides: ['src/components/SideTiles.tsx', /const on = useSwitch\('homeSides'\)/, /if \(!on\) return null/],
  callsHub: ['src/chat/CallsTop.tsx', /useCallsHub = \(\) => useConfig\([^)]*as any\)\?\.callsHub === true\)/],
  callHold: [PAR, /canHold = useConfig\(c => \(c\.cfg\.features as any\)\.callHold === true\)/, /\{live && xtra && \(canHold \|\| held\) \? <Btn/],
  callMini: ['src/lib/callParts.ts', /hosted = \(\) => partOn\('callMini'\)/, /partOn = \(k: CallPart\) => feature\(k\) && wants/],
  hushToGlow: ['src/chat/screens/ChatMedia.tsx', /repostOn = useFeature\('hushToGlow'\)/, /x\.from === 'me' && x\.kind !== 'snap' && repostOn \?/],      // only what this person sent, never a one-time picture
  sealedCache: ['src/chat/cacheSeal.ts', /sealOn = \(\): boolean => Platform\.OS !== 'web' && [^;]*sealedCache === true/],
  webKeyWrap: ['src/chat/e2ee.ts', /wrapOn = \(\) => [^;]*webKeyWrap === true/],
  videoShrink: ['src/lib/media.ts', /!o\.original && .*videoShrink === true \? requireOptionalNativeModule\('VlVideo'\) : null/],
  zapTools: [PAR, /tools = useConfig\(c => \(c\.cfg\.features as any\)\.zapTools === true\)/],
  webShortcuts: [WEB, /keysOn = useFeature\('webShortcuts'\)/, /if \(!WEB \|\| !\(keysOn \|\| sizeOn\)\) return;/],
  webLargeText: [WEB, /sizeOn = useFeature\('webLargeText'\)/, /if \(!WEB \|\| !\(keysOn \|\| sizeOn\)\) return;/],
  webDesktopNotices: [WEB, /noticesOn = useFeature\('webDesktopNotices'\)/, /noticesOn/],
  webDragDrop: [WEB, /dropOn = useFeature\('webDragDrop'\)/, /if \(!WEB \|\| !dropOn\) return;/],
  webDesk: ['src/chat/WebDesk.tsx', /webDesk === true/],
  rtlLayout: ['src/lib/config.ts', /rtlLayout === true/],
  outbox: ['src/chat/screens/HushSettings.tsx', /fOutbox = useFeature\('outbox'\)/, /\{fOutbox \? <CRow/],
  msgMarksFace: ['src/lib/statusMarks.ts', /face: 'msgMarksFace'/],
  'addons.hush.tab': ['src/screens/Addons.tsx', /\{addon\('hush\.tab'\) \? <Row/],
  'adworks.ringLook': ['../web/src/skyline.ts', /if \(m && cfg\?\.features\?\.\['adworks\.ringLook'\] === true\) root\.dataset\.newlook = 'on'; else delete root\.dataset\.newlook/],
  landingDownloadQr: ['../landing/src/pages/Download.tsx', /if \(look\?\.live\?\.landingDownloadQr !== true \|\| .*\) return null/],
};
for (const [key, [file, gate, behind]] of Object.entries(DOORS)) test(`${key}: asked by its own name, and nothing is drawn without it`, () => {
  const s = src(file); assert.match(s, gate); if (behind) assert.match(s, behind);
});
test('the switches of our share list open one app each, and no other', () => {
  const of = { shareSms: 'sms', shareMail: 'mail', shareX: 'posts', shareTelegram: 'channel', shareFacebook: 'social', shareInstagram: 'instagram' };
  assert.deepEqual(appsOn({}), []); for (const [k, id] of Object.entries(of)) { assert.deepEqual(appsOn({ [k]: true }).map(a => a.id), [id]); assert.deepEqual(appsOn({ [k]: 'yes' }), []); }
  assert.match(src('src/components/ShareSheet.tsx'), /\{f\.shareOther === true \? <Row icon="more"/);
});
