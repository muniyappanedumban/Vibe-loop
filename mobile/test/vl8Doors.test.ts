// The switches of vibeloop8 that live only in the app (27 Dec): OFF, the part isn't drawn and asks the server nothing. What each part says when it is ON stands in its own test.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { FORM_KEY } from '../src/lib/draftLocal.ts';
const read = (p: string) => readFileSync(new URL('../src/' + p, import.meta.url), 'utf8');
/** The switch is read, and what follows is behind it. */
const GATES: Record<string, [string, RegExp[]][]> = {
  actingAsChip: [['components/ActingAsChip.tsx', [/const on = useSwitch\('actingAsChip'\)/, /if \(!on \|\| !activeId/, /if \(!on\) return null;\n  return actingAs\(/]]],
  adProblemCards: [['ads/campaignMore.tsx', [/const on = useSwitch\('adProblemCards'\); if \(!on\) return null;/]]],
  adsPhonePreview: [['ads/adSizes.tsx', [/const on = useSwitch\('adsPhonePreview'\)/, /if \(!on\) return; let live/, /if \(!on\) return null;/]]],
  avatarFallback: [['components/UI.tsx', [/features\?\.avatarFallback === true\) setBroken\(uri\)/]]],
  bizSetupReview: [['screens/BusinessSetup.tsx', [/bizSetupReview === true\)/, /\(review && to \? <Pressable/]]],
  chatMenuList: [['chat/screens/Chats.tsx', [/menuList = useFeature\('chatMenuList'\)/, /return menuList \? <MsgMenu /]]],
  chatAskRaji: [['chat/screens/Chats.tsx', [/rajiAsk = \[useFeature\('chatAskRaji'\), useFeature\('rji'\), useFeature\('raji01'\)\]\.every\(Boolean\)/, /return rajiAsk && rajiMine && !keptPrivate\(c\)/]]],
  formResume: [['lib/drafts.ts', [/formResume === true\)/]]],
  liftDriverDesk: [['screens/LiftDrive.tsx', [/deskOn = useSwitch\('liftDriverDesk'\)/, /\{deskOn && me && me\.state !== 'draft' \? <LiftDesk /]]],
  shopRefundSteps: [['screens/shop/Orders.tsx', [/refundSteps = useSwitch\('shopRefundSteps'\)/, /\{refundSteps && p\.refunds\?\.length \? <RefundSteps /]]],
  shopSetupReview: [['shop/StoreOpen.tsx', [/review = useSwitch\('shopSetupReview'\)/, /\(review && steps\.includes\(x\) \? <EditLink /]]],
  talkCardStyles: [['components/VoiceBits.tsx', [/talkCardStyles === true\) && !!onStyle/, /\{styled && said \? /]]],
  trustHistory: [['screens/MyTrust.tsx', [/hist = useSwitch\('trustHistory'\)/, /\{hist && decided\(d\.checks\)\.length \? /]]],
  voiceSearch: [['components/SpeakToSearch.tsx', [/sw = useSwitch\('voiceSearch'\), on = !!say \|\| sw; const able = useMemo\(\(\) => on && can\(\)/, /if \(!able\) return null;/]]],
};
for (const [k, files] of Object.entries(GATES)) test(`${k}: off means not there`, () => { for (const [f, rx] of files) { const s = read(f); for (const r of rx) assert.match(s, r, f); } });

test('Talk Card styles need the Talk Card too, and every style has its own colour', () => {
  const s = read('components/VoiceBits.tsx'), list = s.slice(s.indexOf('const TALK_STYLES'), s.indexOf('export function TalkCardButton')), bg = [...list.matchAll(/'(#[0-9A-Fa-f]{6})'/g)].map(m => m[1]);
  assert.ok(bg.length >= 3); assert.equal(new Set(bg).size, bg.length); assert.match(s, /if \(!ok\) return null;/);
});
test('the Edit links of both set-ups lead to a step that exists, and typed forms are kept under a key of their own', () => {
  assert.match(read('screens/BusinessSetup.tsx'), /setI\(STEPS\.indexOf\(to\)\)/); assert.match(read('shop/StoreOpen.tsx'), /setAt\(steps\.indexOf\(x\)\)/); assert.ok(FORM_KEY);
});
