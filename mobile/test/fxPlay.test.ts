// The person's own switch for the send effects (chatSendFx, OFF): "Play effects sent to me", Hush settings > Chats. R-fxPlay, 27 Dec.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
test('the pref exists, is on unless turned off, and has a setter', () => {
  const s = src('chat/smart.tsx'); assert.match(s, /fxPlay\?: boolean; setFxPlay: \(on: boolean\) => void;/); assert.match(s, /fxPlay: true, setFxPlay: on => set\(\{ fxPlay: on \}\)/);
});
test('effects that arrive, and "play again", both honour the switch; the hooks are always called (no short circuit before a hook)', () => {
  const s = src('chat/SendFx.tsx'); assert.match(s, /const useFxMine = \(\) => useChatPrefs\(x => x\.fxPlay\) !== false;/);
  assert.equal(s.match(/const mine = useFxMine\(\), on = useSendFxOn\('hush'\) && mine;/g)?.length, 2); assert.doesNotMatch(s, /&& useFxMine\(\)/);
});
test('the row sits in Hush settings > Chats, only while the admin switch is on, and toggles the pref', () => {
  const s = src('chat/screens/HushSettings.tsx'); assert.match(s, /fxAdmin = useSendFxOn\('hush'\)/);
  assert.match(s, /\{fxAdmin \? <CRow [^\n]*fx_play[^\n]*value=\{fxUser !== false\} onChange=\{v => useChatPrefs\.getState\(\)\.setFxPlay\(v\)\}/);
});
