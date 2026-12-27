// LoopVib Chat send effects (owner 26 Dec, "LoopVib Chat — Effects Engine" and the "social engines" page; features.chatSendFx, OFF) and the mood
// set's moving parts in a chat: the effect chips above the box (three groups, long press to preview), ONE list of 37 effects on a bubble
// (SendFxPlay: arrive and play; SendFxHide: the six that keep the words hidden), the falling mood emoji, magic words played full screen
// (features.chatMagicWords, OFF), the burst on a reaction, a quote that jumps to its message, and the web app's hover and effect styles.
// Each effect is also OFF until the admin switches it on (config chatMoodSet.effectsOn). Off: every part draws exactly what was there before.
// Phone: React Native Animated (native driver). Web app (same code in the browser): whole-bubble moves are one CSS class per effect, set only
// only while one plays (sendFxRule: once per message, on what came while the chat is open or the newest unread one when it opens) and taken
// off after the effect's time + 100 ms; hover styles; prefers-reduced-motion stops it.
// Who may move, in the effects engine's order (lib/motion useMotion -> motionAllow.placeAllowed): the phone's Reduce Motion and plain mode first,
// then the admin's motion master and areas, then "Less motion" (motionRules.motionLevel); hush.mood_send_fx, _fx_rain, _react_burst are heavy
// motion places, so they stay still on a low-end or low-battery phone unless the admin lets heavy motion play there (motion.heavyLowEnd).
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Animated, AppState, Easing, Platform, ScrollView, StyleSheet, Text, View, useWindowDimensions, type StyleProp, type TextStyle, type ViewStyle } from 'react-native';
import { t as $t } from '../lib/config';
import { PressScale, useMotion } from '../lib/motion';
import { C, vfs, vsp } from '../theme/tokens';
import { liveSheet } from '../theme/liveSheet';
import { DUR } from '../theme/motionTokens';
import { EFFECTS, FX_GROUPS, fxPic, home, isEffect, isHideFx, moodPlain, MOODS, onEffects, onPatterns, onShades, PHONE_RAIN_MAX, QUICK_MOODS, rainSet, remix, type EffectId, type FxGroup } from '../lib/moodSet';
import { useMagicOn, useMoodGates, useMoodSetOn, useSendFxOn } from '../lib/moodGates';
import { useChatPrefs } from './smart';
/** The person's own switch (Hush settings, Chats: "Play effects sent to me", on unless turned off): off, nothing sent to me plays, nor plays again. */
const useFxMine = () => useChatPrefs(x => x.fxPlay) !== false;
import { askMagic, askRain, chatQuake, excerpt, fxClose, fxShouldPlay, fxTrack, magicMatch, magicOnce, onMagic, onQuake, onRain, onReplay, onShake, openedHere, QUAKE_MS, QUOTE_SHAKE_MS, rainRoom, replayFx, shakeMsg, type RainAsk } from '../lib/sendFxRule';
import { readOpened } from './fxOpenedStore';
import { MoodEmoji } from '../components/MoodEmoji';
import { MoodLine } from './MoodText';
import { useChat } from './useChat';
import { bubbleLook, CSS_FX, EASING, EMBER, FxCtx, FxOver, FxText, FxUnder, PLAY_CSS, type Play } from './SendFxPlay';
import { useHushed } from './SendFxHide';
export { FxText } from './SendFxPlay';
export { useHushed } from './SendFxHide';

const WEB = Platform.OS === 'web';
const ND = !WEB;
const VIOLET = '#8b5cf6';

// ---------------------------------------------------------------- web app styles (one <style>, added once, only when a part is on)
const EASE = 'cubic-bezier(.2,.9,.25,1)';
const CSS = `
@keyframes lvfxblink{50%{opacity:.3}}
@keyframes lvfxdrift{0%{transform:translate(60px,26px) rotate(7deg);opacity:0}}
@keyframes lvfxslam{0%{transform:scale(2.6);opacity:0}60%{transform:scale(.93)}}
@keyframes lvfxpost{0%{transform:perspective(600px) rotateX(-85deg);opacity:0}}
@keyframes lvfxpop{0%{transform:scale(.2);opacity:0}}
@keyframes lvfxshake{15%{transform:translateX(-11px) rotate(-2deg)}30%{transform:translateX(9px) rotate(2deg)}45%{transform:translateX(-7px)}60%{transform:translateX(5px)}80%{transform:translateX(-2px)}}
@keyframes lvfxripple{0%{transform:scale(1);opacity:.9}100%{transform:scale(1.5);opacity:0}}
[data-lvfx]{border-radius:18px}
[data-lvfx="blink"]{animation:lvfxblink .9s ease-in-out 3}
[data-lvfx="drift"]{animation:lvfxdrift 1.5s ${EASE}}
[data-lvfx="slam"]{animation:lvfxslam .55s cubic-bezier(.3,1.6,.4,1)}
[data-lvfx="post"]{animation:lvfxpost .9s ${EASE};transform-origin:top}
[data-lvfx="pop"]{animation:lvfxpop .5s cubic-bezier(.3,1.7,.4,1)}
[data-lvfx="shake"]{animation:lvfxshake .6s}
[data-lvfx="jump"]{animation:lvfxshake .7s}
[data-lvfx="ripple"]::before{content:"";position:absolute;inset:0;border-radius:18px;border:2px solid rgba(139,92,246,.9);animation:lvfxripple 1.6s ease-out 2;pointer-events:none;opacity:0}
[data-lvhush]{filter:blur(9px);opacity:.5;user-select:none}
[data-lvh]{transition:transform .18s ${EASE},box-shadow .18s ${EASE},background-color .18s ${EASE},filter .18s ${EASE}}
@media (hover:hover){
[data-lvh="row"]:hover{transform:translateX(3px) !important}
[data-lvh="react"]:hover{transform:translateY(-3px) scale(1.08) !important}
[data-lvh="quote"]:hover{transform:translateX(3px) !important;filter:brightness(1.08)}
[data-lvh="fx"]:hover{transform:translateY(-3px) !important;box-shadow:0 6px 18px rgba(139,92,246,.35)}
[data-lvh="send"]:hover{transform:scale(1.12) rotate(14deg) !important;box-shadow:0 0 18px rgba(139,92,246,.45)}
[data-lvh="cell"]:hover{transform:scale(1.5) !important;z-index:2}
[data-lvh="icon"]:hover{transform:translateY(-2px) scale(1.06) !important}
}
[data-lvh="send"]:active{transform:scale(.9) !important}
@media (prefers-reduced-motion:reduce){[data-lvfx],[data-lvfx] *,[data-lvfx]::before,[data-lvh]{animation:none !important;transition:none !important}[data-lvh]:hover,[data-lvh]:active{transform:none !important}}
`;
let cssIn = false;
/** The web app's effect and hover styles; nothing on the phone. */
export function useMoodCss(on: boolean) {
  useEffect(() => {
    if (!WEB || !on || cssIn || typeof document === 'undefined') return;
    const el = document.createElement('style'); el.id = 'lv-mood-fx'; el.textContent = CSS + PLAY_CSS; document.head.appendChild(el); cssIn = true;
  }, [on]);
}
/** A hover style from the table above, for a web element (nothing on the phone). */
export const hover = (kind: 'row' | 'react' | 'quote' | 'fx' | 'send' | 'cell' | 'icon', on = true): any => (WEB && on ? { dataSet: { lvh: kind } } : {});

/** A row of a chat list on the web app: it moves a little under the pointer while the mood set is on. The phone, and off: the row alone. */
export function MoodRow({ children }: { children: React.ReactNode }) {
  const on = useMoodSetOn('hush'); useMoodCss(on);
  return WEB && on ? <View {...hover('row')}>{children}</View> : <>{children}</>;
}

// ---------------------------------------------------------------- names (literal keys for the string sweep; the same English as moodSet FX_TEXT)
export const fxName = (f: EffectId): string => ({
  ember: $t('app.chat.SendFx.ember', 'Ember'), paper_plane: $t('app.chat.SendFx.paper_plane', 'Paper plane'), origami: $t('app.chat.SendFx.origami', 'Origami'),
  rubber_stamp: $t('app.chat.SendFx.rubber_stamp', 'Rubber stamp'), zip_open: $t('app.chat.SendFx.zip_open', 'Zip open'), stage_light: $t('app.chat.SendFx.stage_light', 'Stage light'),
  lift_doors: $t('app.chat.SendFx.lift_doors', 'Lift doors'), domino: $t('app.chat.SendFx.domino', 'Domino'), heavy: $t('app.chat.SendFx.heavy', 'Heavy'),
  drift: $t('app.chat.SendFx.drift', 'Drift'), slam: $t('app.chat.SendFx.slam', 'Slam'), post: $t('app.chat.SendFx.post', 'Post'),
  popcorn: $t('app.chat.SendFx.popcorn', 'Popcorn'), jelly: $t('app.chat.SendFx.jelly', 'Jelly'), key_clack: $t('app.chat.SendFx.key_clack', 'Key clack'),
  magnet: $t('app.chat.SendFx.magnet', 'Magnet'), crowd_wave: $t('app.chat.SendFx.crowd_wave', 'Crowd wave'), heartline: $t('app.chat.SendFx.heartline', 'Heartline'),
  slot_spin: $t('app.chat.SendFx.slot_spin', 'Slot spin'), sand: $t('app.chat.SendFx.sand', 'Sand'), sign_shop: $t('app.chat.SendFx.sign_shop', 'Sign shop'),
  ink_drop: $t('app.chat.SendFx.ink_drop', 'Ink drop'), sky_lanterns: $t('app.chat.SendFx.sky_lanterns', 'Sky lanterns'), kite_tail: $t('app.chat.SendFx.kite_tail', 'Kite tail'),
  rangoli_burst: $t('app.chat.SendFx.rangoli_burst', 'Rangoli burst'), word_train: $t('app.chat.SendFx.word_train', 'Word train'), drum_roll: $t('app.chat.SendFx.drum_roll', 'Drum roll'),
  blink: $t('app.chat.SendFx.blink', 'Blink'), pop: $t('app.chat.SendFx.pop', 'Pop'), shake: $t('app.chat.SendFx.shake', 'Shake'), ripple: $t('app.chat.SendFx.ripple', 'Ripple'),
  foggy: $t('app.chat.SendFx.foggy', 'Foggy window'), scratch_ticket: $t('app.chat.SendFx.scratch_ticket', 'Scratch ticket'), two_thumbs: $t('app.chat.SendFx.two_thumbs', 'Two thumbs'),
  mirror_note: $t('app.chat.SendFx.mirror_note', 'Mirror note'), candle_read: $t('app.chat.SendFx.candle_read', 'Candle read'), ribbon_box: $t('app.chat.SendFx.ribbon_box', 'Ribbon box'),
})[f];
const fxHint = (f: EffectId): string => ({
  ember: $t('app.chat.SendFx.ember_hint', 'Warms up from the edges and lets off sparks'), paper_plane: $t('app.chat.SendFx.paper_plane_hint', 'Flies in, lands and unfolds into your message'),
  origami: $t('app.chat.SendFx.origami_hint', 'Four folds open one after another'), rubber_stamp: $t('app.chat.SendFx.rubber_stamp_hint', 'A big stamp drops and leaves your words in ink'),
  zip_open: $t('app.chat.SendFx.zip_open_hint', 'A zipper runs across and the bubble opens'), stage_light: $t('app.chat.SendFx.stage_light_hint', 'The room goes dark and a beam finds your words'),
  lift_doors: $t('app.chat.SendFx.lift_doors_hint', 'Counts the floors, then the doors slide open'), domino: $t('app.chat.SendFx.domino_hint', 'Letter tiles stand up one after another'),
  heavy: $t('app.chat.SendFx.heavy_hint', 'Lands so hard that the chat shakes and cracks'), drift: $t('app.chat.SendFx.drift_hint', 'Floats in from the side'),
  slam: $t('app.chat.SendFx.slam_hint', 'Smashes in oversized'), post: $t('app.chat.SendFx.post_hint', 'Unfolds like a notice board'),
  popcorn: $t('app.chat.SendFx.popcorn_hint', 'Letters pop up out of the pan'), jelly: $t('app.chat.SendFx.jelly_hint', 'Wobbles like jelly every time it is touched'),
  key_clack: $t('app.chat.SendFx.key_clack_hint', 'Each letter is a key that gets pressed'), magnet: $t('app.chat.SendFx.magnet_hint', 'Scattered letters fly together'),
  crowd_wave: $t('app.chat.SendFx.crowd_wave_hint', 'A tiny crowd holds up your letters'), heartline: $t('app.chat.SendFx.heartline_hint', 'Beats in time with a pulse line'),
  slot_spin: $t('app.chat.SendFx.slot_spin_hint', 'Letters spin round and lock in'), sand: $t('app.chat.SendFx.sand_hint', 'Grains blow in and settle into words'),
  sign_shop: $t('app.chat.SendFx.sign_shop_hint', 'Flickers on like a shop sign at night'), ink_drop: $t('app.chat.SendFx.ink_drop_hint', 'A drop falls, spreads and shows the words'),
  sky_lanterns: $t('app.chat.SendFx.sky_lanterns_hint', 'Every word floats up on its own lantern'), kite_tail: $t('app.chat.SendFx.kite_tail_hint', 'Your words fly on the tail of a kite'),
  rangoli_burst: $t('app.chat.SendFx.rangoli_burst_hint', 'A powder pattern blooms behind your words'), word_train: $t('app.chat.SendFx.word_train_hint', 'Your words roll in, one carriage each'),
  drum_roll: $t('app.chat.SendFx.drum_roll_hint', 'Counts three, two, one, then boom'), blink: $t('app.chat.SendFx.blink_hint', 'Blinks three times when it arrives'),
  pop: $t('app.chat.SendFx.pop_hint', 'A confetti burst'), shake: $t('app.chat.SendFx.shake_hint', 'Shakes the bubble'), ripple: $t('app.chat.SendFx.ripple_hint', 'Rings spread out'),
  foggy: $t('app.chat.SendFx.foggy_hint', 'Hidden by mist until they wipe it clear'), scratch_ticket: $t('app.chat.SendFx.scratch_ticket_hint', 'Rub off the silver to see the message'),
  two_thumbs: $t('app.chat.SendFx.two_thumbs_hint', 'Opens while they hold it with two fingers'), mirror_note: $t('app.chat.SendFx.mirror_note_hint', 'Written backwards; tap to turn it round'),
  candle_read: $t('app.chat.SendFx.candle_read_hint', 'Invisible until a flame passes underneath'), ribbon_box: $t('app.chat.SendFx.ribbon_box_hint', 'Pull the bow and the lid pops off'),
})[f];
const groupName = (g: FxGroup): string => ({ arrive: $t('app.chat.SendFx.g_arrive', 'Arrive'), play: $t('app.chat.SendFx.g_play', 'Play'), hide: $t('app.chat.SendFx.g_hide', 'Hide') })[g];

// ---------------------------------------------------------------- the chips above the box
/** A long press on a chip plays the effect once on a sample bubble (the words being written, or a sample), then it goes. */
function FxPeek({ f, n, text, onDone }: { f: EffectId; n: number; text: string; onDone: () => void }) {
  useEffect(() => { const t = setTimeout(onDone, EFFECTS[f].group === 'hide' ? 2600 : EFFECTS[f].ms + 900); return () => clearTimeout(t); }, []);
  const words = excerpt(text, 60) || $t('app.chat.SendFx.peek_sample', 'See you at six');
  const id = `peek-${f}-${n}`;
  return <View style={s.peek} accessibilityLiveRegion="polite" accessibilityLabel={`${$t('app.chat.SendFx.peek', 'Preview')}: ${fxName(f)}`}>
    <SendFx fx={f} id={id} at={n} text={words} preview><View style={s.peekBub}><FxText fx={f} id={id} text={words} ink="#fff"><Text style={s.peekT}><MoodLine s={words} size={18} /></Text></FxText></View></SendFx>
  </View>;
}
/** "None" first, then the effects the admin switched on, in three groups. Hidden while the switch is off, in an encrypted chat, and for anything but words. */
export function EffectBar({ value, onChange, sealed = false, room, sample = '' }: { value: EffectId | null; onChange: (f: EffectId | null) => void; sealed?: boolean; room?: string | null; sample?: string }) {
  const on = useSendFxOn('hush'); const g = useMoodGates(); const mo = useMotion('hush.mood_press');
  const [peek, setPeek] = useState<{ f: EffectId; n: number } | null>(null);
  useMoodCss(on);
  const list = onEffects(g);
  useEffect(() => { if (value && (!on || sealed || !list.includes(value))) onChange(null); }, [on, sealed, value, list.join()]);
  if (!on || sealed || !list.length) return null;
  const none = $t('app.chat.SendFx.none', 'None');
  const look = (f: EffectId) => setPeek({ f, n: Date.now() });
  const chip = (f: EffectId | null) => { const sel = value === f; return (
    <PressScale key={f ?? 'none'} scaleTo={mo ? 0.94 : 1} onPress={() => onChange(f)} onLongPress={f ? () => look(f) : undefined} delayLongPress={350}
      accessibilityRole="radio" accessibilityState={{ selected: sel }} accessibilityLabel={`${$t('app.chat.SendFx.effect', 'Effect')}: ${f ? fxName(f) : none}`}
      accessibilityHint={f ? `${fxHint(f)}. ${$t('app.chat.SendFx.peek_hint', 'Long press to preview')}` : undefined}
      accessibilityActions={f ? [{ name: 'longpress', label: $t('app.chat.SendFx.peek', 'Preview') }] : undefined}
      onAccessibilityAction={f ? (e: any) => { if (e.nativeEvent.actionName === 'longpress') look(f); } : undefined}
      style={[s.chip, sel && s.chipOn]} {...hover('fx')}>
      {f ? <MoodEmoji tok={fxPic(f, g.iconStyle, room)} size={20} hidden /> : null}<Text style={[s.chipT, sel && s.chipTOn]}>{f ? fxName(f) : none}</Text>
    </PressScale>); };
  return <View style={s.bar}>
    {peek ? <FxPeek key={peek.n} f={peek.f} n={peek.n} text={sample} onDone={() => setPeek(null)} /> : null}
    <ScrollView horizontal showsHorizontalScrollIndicator={false} keyboardShouldPersistTaps="handled" contentContainerStyle={s.barIn} accessibilityRole="radiogroup" accessibilityLabel={$t('app.chat.SendFx.bar', 'Send effect')}>
      {chip(null)}
      {FX_GROUPS.map(gr => { const fs = list.filter(f => EFFECTS[f].group === gr); return fs.length ? <React.Fragment key={gr}><Text style={s.grp} accessibilityRole="header">{groupName(gr)}</Text>{fs.map(f => chip(f))}</React.Fragment> : null; })}
    </ScrollView>
    {value && isHideFx(value) ? <Text style={s.note}>{$t('app.chat.SendFx.hide_note', 'Hidden until they open it. It is not extra private: it is kept like any other message.')}</Text> : null}
  </View>;
}

// ---------------------------------------------------------------- a bubble's effect
/** Wraps one bubble. The effect plays once per message (sendFxRule.fxShouldPlay: it came while the chat is open, or it is the newest unread one
 *  when the chat opens; useFxOpen tells the rule the chat's list), and again from the long-press sheet's "Play the effect again"; "Post" keeps its
 *  notice border; jelly wobbles again when touched; a tapped quote shakes its message for 700 ms; heavy shakes every bubble on screen once.
 *  A message without an effect of its own may play a magic word full screen (on arrival, or when a hidden one is opened; once per message).
 *  The effect's name is read out with the message. `preview`: the chips' long press (no falling emoji, no shake of the chat, no magic words). */
export function SendFx({ fx, id, text, children, accent = VIOLET, preview = false }: { fx?: string | null; id: string; /** not used since the open-list rule */ at?: number; text: string; children: React.ReactNode; accent?: string; preview?: boolean }) {
  const on = useSendFxOn('hush'); const moodOn = useMoodSetOn('hush'); const magicOn = useMagicOn('hush'); const g = useMoodGates();
  const moFx = useMotion('hush.mood_send_fx'); const moJump = useMotion('hush.mood_quote_jump');
  const eff: EffectId | null = on && isEffect(fx) && g.effectsOn.includes(fx) ? fx : null;
  const [play, setPlay] = useState<Play | null>(null); const [round, setRound] = useState(0); const [box, setBox] = useState({ w: 0, h: 0 });
  const v = useRef(new Animated.Value(0)).current; const q = useRef(new Animated.Value(0)).current;
  const hushed = useHushed(fx, id); const wasHushed = useRef(hushed);
  const ctx = useMemo(() => ({ play, v, w: box.w }), [play, box.w]);
  useMoodCss(on || moodOn);
  const magic = () => { if (preview || !magicOn || !moFx || !magicOnce(id)) return; const m = magicMatch(text, g.magic, g.effectsOn); if (m) askMagic({ id, fx: m.fx, phrase: m.phrase, lang: m.lang }); };
  const start = (f: EffectId) => {      // the bubble's own effect, and its falling emoji
    if (moFx && !isHideFx(f)) { setPlay(f); setRound(n => n + 1); }
    const d = EFFECTS[f];
    if (!d.rain || preview) return;
    const r = rainSet(f, text, g); const go = () => askRain({ set: r.set, mix: r.mix, n: d.rain });
    if (f !== 'drum_roll') { go(); return; }
    const t = setTimeout(go, d.ms * 0.62); return () => clearTimeout(t);      // drum roll: they fall on the boom
  };
  useEffect(() => {
    if (!on || (!WEB && AppState.currentState !== 'active')) return;
    if (!eff) { if (magicOn && !isHideFx(fx) && fxShouldPlay(id)) magic(); return; }
    if (!fxShouldPlay(id)) return;
    return start(eff);
  }, [eff, id]);
  useEffect(() => { if (!eff || preview || isHideFx(eff)) return; let stop: (() => void) | undefined; const off = onReplay(x => { if (x === id && moFx) { stop?.(); stop = start(eff); } }); return () => { off(); stop?.(); }; }, [eff, id, moFx, text]);
  useEffect(() => { if (wasHushed.current && !hushed && openedHere(id)) magic(); wasHushed.current = hushed; }, [hushed]);      // opened just now, not read back from the phone
  useEffect(() => onShake(x => { if (x === id && moJump) setPlay('jump'); }), [id, moJump]);
  useEffect(() => { if (!on || !moFx || preview) return; return onQuake(() => { q.setValue(0); Animated.timing(q, { toValue: 1, duration: QUAKE_MS, easing: Easing.linear, useNativeDriver: ND }).start(); }); }, [on, moFx, preview]);
  useEffect(() => {
    if (!play) return;
    const ms = play === 'jump' ? QUOTE_SHAKE_MS : EFFECTS[play].ms; const done = () => setPlay(null);
    const loops = play === 'blink' ? 3 : play === 'ripple' ? 2 : 1;
    const quake = play === 'heavy' && !preview ? setTimeout(chatQuake, ms * 0.35) : undefined;
    v.setValue(0); const a = Animated.timing(v, { toValue: loops, duration: ms, easing: EASING[play] ?? Easing.linear, useNativeDriver: ND });
    a.start(({ finished }) => { if (finished && !WEB) done(); });
    const t = WEB ? setTimeout(done, ms + 100) : undefined;      // the web class comes off after the effect's time + 100 ms
    return () => { a.stop(); if (t) clearTimeout(t); if (quake) clearTimeout(quake); };
  }, [play, round]);
  if (!on && !moodOn) return <>{children}</>;
  const poke = eff === 'jelly' && moFx ? () => setPlay(p => p ?? 'jelly') : undefined;
  const css = WEB && !!play && CSS_FX.has(play);
  const look = play && !css ? bubbleLook(play, v) : {};
  return <Animated.View onLayout={eff ? (e: any) => { const { width: w, height: h } = e.nativeEvent.layout; setBox(b => (Math.abs(b.w - w) > 1 || Math.abs(b.h - h) > 1 ? { w, h } : b)); } : undefined}
    {...((poke ? (WEB ? { onMouseDown: poke } : { onTouchStart: poke }) : {}) as any)}
    style={{ position: 'relative', transform: [{ translateX: q.interpolate({ inputRange: [0, 0.2, 0.4, 0.6, 0.8, 1], outputRange: [0, -6, 5, -3, 2, 0] }) }] }}>
    {play ? <FxUnder p={play} v={v} w={box.w} h={box.h} /> : null}
    <Animated.View {...(css ? { dataSet: { lvfx: play } } : {})} style={look.outer}>
      {look.halo ? <Animated.View pointerEvents="none" style={[s.halo, { backgroundColor: play === 'ember' ? EMBER : accent }, look.halo]} /> : null}
      <FxCtx.Provider value={ctx}>{children}</FxCtx.Provider>
      {look.ring ? <Animated.View pointerEvents="none" style={[s.ring, { borderColor: accent }, look.ring]} /> : null}
      {eff === 'post' ? <View pointerEvents="none" style={s.post}><View style={s.postIn} /></View> : null}
    </Animated.View>
    {play && box.w ? <FxOver p={play} v={v} w={box.w} h={box.h} accent={accent} /> : null}
    {eff && !preview ? <Text style={s.sr}>{`${$t('app.chat.SendFx.sent_with', 'Sent with the effect')} ${fxName(eff)}`}</Text> : null}
  </Animated.View>;
}

/** The open chat's list, told to the play rule (sendFxRule.fxTrack) as it is drawn. Call it in the chat's screen right after the unread line is
 *  fixed and before anything returns early. `first`: the first unread id when the chat opened (null: none; undefined: not known yet). Also reads,
 *  once, which hidden messages were opened on this phone (chat/fxOpenedStore). Off (chatSendFx): nothing. */
type FxMsg = { id: string; from?: string; effect?: string | null; text?: string; deleted?: boolean };
export function useFxOpen(cid: string, msgs: readonly FxMsg[], first: string | null | undefined) {
  const mine = useFxMine(), on = useSendFxOn('hush') && mine; const magicOn = useMagicOn('hush'); const g = useMoodGates();
  const seen = useRef(''); const openedFor = useRef('');
  useEffect(() => { if (on) readOpened(); }, [on]);
  useEffect(() => () => fxClose(cid), [cid]);
  if (!on || first === undefined || !msgs.length) return;
  const key = `${cid}|${msgs.length}|${msgs[0].id}|${msgs[msgs.length - 1].id}`; if (seen.current === key) return; seen.current = key;
  const opening = openedFor.current !== cid; openedFor.current = cid;
  fxTrack(cid, msgs, opening ? first : undefined, m => !m.deleted && (isEffect(m.effect) && g.effectsOn.includes(m.effect) ? !isHideFx(m.effect) : !isHideFx(m.effect) && magicOn && !!m.text && !!magicMatch(m.text, g.magic, g.effectsOn)));
}
/** "Play the effect again" in a message's long-press sheet: for a message whose effect plays (not the hide group) or that holds a magic word, while
 *  the switch is on and motion is allowed. Gives what the chip does, or null (no chip). */
export function useFxAgain(): (m: FxMsg | null | undefined) => (() => void) | null {
  const mine = useFxMine(), on = useSendFxOn('hush') && mine; const magicOn = useMagicOn('hush'); const g = useMoodGates(); const moFx = useMotion('hush.mood_send_fx');
  return m => {
    if (!on || !moFx || !m || m.deleted || isHideFx(m.effect)) return null;
    if (isEffect(m.effect) && g.effectsOn.includes(m.effect)) return () => replayFx(m.id);
    const hit = magicOn && m.text ? magicMatch(m.text, g.magic, g.effectsOn) : null;
    return hit ? () => askMagic({ id: `again-${m.id}-${Date.now()}`, fx: hit.fx, phrase: hit.phrase, lang: hit.lang }) : null;
  };
}

/** Magic words, full screen: the matched phrase on a big bubble, played by the same player, over the open chat. Never touchable or read out. */
function MagicStage({ m }: { m: { id: string; fx: EffectId; phrase: string; at: number } }) {
  const id = `magic-${m.id}`;
  return <View style={[StyleSheet.absoluteFill, s.stage]}>
    <SendFx fx={m.fx} id={id} at={m.at} text={m.phrase}><View style={s.stageBub}><FxText fx={m.fx} id={id} text={m.phrase} ink="#fff" scale={2}><Text style={s.stageT}><MoodLine s={m.phrase} size={34} /></Text></FxText></View></SendFx>
  </View>;
}

// ---------------------------------------------------------------- falling mood emoji
type Piece = { k: number; tok: string; x: number; z: number; dur: number; delay: number };
function Drop({ p, w, h, onEnd }: { p: Piece; w: number; h: number; onEnd: (k: number) => void }) {
  const v = useRef(new Animated.Value(0)).current;
  useEffect(() => { const a = Animated.timing(v, { toValue: 1, duration: p.dur, delay: p.delay, easing: Easing.linear, useNativeDriver: ND }); a.start(({ finished }) => { if (finished) onEnd(p.k); }); return () => a.stop(); }, []);
  const i = (o: any[]) => v.interpolate({ inputRange: [0, 1], outputRange: o });
  return <Animated.View style={{ position: 'absolute', top: -60, left: p.x * w, width: p.z, height: p.z, opacity: i([1, 0.2]), transform: [{ translateY: i([0, h * 1.15]) }, { rotate: i(['0deg', '540deg']) }, { scale: i([1, 0.6]) }] }}>
    <MoodEmoji tok={p.tok} size={p.z} hidden />
  </Animated.View>;
}
/** One layer over the open chat. At most 24 at once; none with Reduce Motion, a low-end phone or low battery (heavy motion place
 *  hush.mood_fx_rain), with the admin's "particles" gate off, or while the app is in the background. Never touchable, never read out.
 *  Magic words play here too, one at a time (heavy motion place hush.mood_send_fx; a second one while one plays is skipped). */
export function FxRain() {
  const fxOn = useSendFxOn('hush'); const on = useMotion('hush.mood_fx_rain'); const g = useMoodGates(); const magicOn = useMagicOn('hush'); const moFx = useMotion('hush.mood_send_fx');
  const [list, setList] = useState<Piece[]>([]); const live = useRef(0); const seq = useRef(0);
  const [stage, setStage] = useState<{ id: string; fx: EffectId; phrase: string; at: number } | null>(null);
  useEffect(() => {
    if (!magicOn || !moFx) return;
    return onMagic(h => {
      if (!isEffect(h.fx) || (!WEB && AppState.currentState !== 'active') || (WEB && typeof document !== 'undefined' && document.hidden)) return;
      setStage(s0 => s0 ?? { id: h.id, fx: h.fx as EffectId, phrase: h.phrase, at: Date.now() });
    });
  }, [magicOn, moFx]);
  useEffect(() => { if (!stage) return; const t = setTimeout(() => setStage(null), EFFECTS[stage.fx].ms + 800); return () => clearTimeout(t); }, [stage]);
  const { width, height } = useWindowDimensions();
  useEffect(() => {
    if (!fxOn || !on || !g.particles) return;
    return onRain((a: RainAsk) => {
      if (AppState.currentState !== 'active' && !WEB) return;
      if (WEB && typeof document !== 'undefined' && document.hidden) return;
      const n = rainRoom(a.n, live.current, PHONE_RAIN_MAX); if (!n) return;
      const sh = onShades(g), pt = onPatterns(g);
      const add = Array.from({ length: n }, (_, k): Piece => { const t = a.set[k % a.set.length]; return { k: ++seq.current, tok: a.mix ? remix(t, sh, pt) : t, x: Math.random() * 0.96, z: 24 + Math.random() * 30, dur: 2000 + Math.random() * 2000, delay: Math.random() * 500 }; });
      live.current += n; setList(l => [...l, ...add]);
    });
  }, [fxOn, on, g]);
  const gone = useCallback((k: number) => { live.current = Math.max(0, live.current - 1); setList(l => l.filter(p => p.k !== k)); }, []);
  if (!list.length && !stage) return null;
  return <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={[StyleSheet.absoluteFill, { overflow: 'hidden', zIndex: 900 }]}>
    {stage ? <MagicStage key={stage.id} m={stage} /> : null}
    {list.map(p => <Drop key={p.k} p={p} w={width} h={height} onEnd={gone} />)}
  </View>;
}

// ---------------------------------------------------------------- a reaction's burst
function Spark({ tok, size, onEnd }: { tok: string; size: number; onEnd?: () => void }) {
  const v = useRef(new Animated.Value(0)).current; const d = useRef({ x: Math.random() * 160 - 80, y: -40 - Math.random() * 90 }).current;
  useEffect(() => { const a = Animated.timing(v, { toValue: 1, duration: DUR.long, easing: Easing.bezier(0.2, 0.9, 0.25, 1), useNativeDriver: ND }); a.start(() => onEnd?.()); return () => a.stop(); }, []);
  const i = (o: any[]) => v.interpolate({ inputRange: [0, 1], outputRange: o });
  return <Animated.View style={{ position: 'absolute', left: -size / 2, top: -size / 2, opacity: i([1, 0]), transform: [{ translateX: i([0, d.x]) }, { translateY: i([0, d.y]) }, { scale: i([0.3, 1.4]) }] }}><MoodEmoji tok={tok} size={size} hidden /></Animated.View>;
}
/** A few copies fly up when a reaction is added (the count went up after the first draw). Heavy motion place hush.mood_react_burst; at most 8. */
export function MoodBurst({ tok, count, size = 22 }: { tok: string; count: number; size?: number }) {
  const on = useMotion('hush.mood_react_burst'); const g = useMoodGates();
  const prev = useRef(count); const [shot, setShot] = useState(0);
  useEffect(() => { if (count > prev.current && on && g.particles && (WEB || AppState.currentState === 'active')) setShot(x => x + 1); prev.current = count; }, [count]);
  if (!shot) return null;
  return <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={{ position: 'absolute', left: '50%', top: '50%', zIndex: 5 }}>
    {Array.from({ length: 8 }, (_, k) => <Spark key={`${shot}-${k}`} tok={tok} size={size} onEnd={k === 7 ? () => setShot(0) : undefined} />)}
  </View>;
}

// ---------------------------------------------------------------- quick mood reactions
/** What older apps show for a mood reaction (the first default quick reaction); the token itself goes in `tok`. */
export const MOOD_REACT_MOJI = 3;
/** Under a long-press, with the mood set on: the 10 quick moods in their home shade and pattern (the caller's "+" opens the full picker).
 *  Off: the caller's own row, unchanged. */
export function MoodQuickBar({ onPick, children }: { onPick: (tok: string) => void; children: React.ReactNode }) {
  const on = useMoodSetOn('hush'); const g = useMoodGates(); const mo = useMotion('hush.mood_press');
  useMoodCss(on);
  if (!on) return <>{children}</>;
  return <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ flex: 1 }} contentContainerStyle={{ gap: 2, alignItems: 'center' }} keyboardShouldPersistTaps="handled">
    {QUICK_MOODS.filter(m => !g.moodsOff.includes(m)).map(m => <PressScale key={m} scaleTo={mo ? 0.88 : 1} onPress={() => onPick(home(m))} accessibilityRole="button"
      accessibilityLabel={`${$t('app.chat.SendFx.react', 'React')} ${MOODS[m][0]}`} style={s.quick} {...hover('react')}><MoodEmoji tok={home(m)} size={34} hidden /></PressScale>)}
  </ScrollView>;
}

// ---------------------------------------------------------------- a quote
/** The quoted message above a reply. Off: exactly today's box. On: tokens drawn, 140 characters at most, a hidden message named only,
 *  a removed one says so and is not a button; a tap opens the original where it is and shakes it for 700 ms. */
export function MoodQuote({ q, cid, box, ink, words, onJump }: { q: { id?: string; text: string }; cid: string; box: StyleProp<ViewStyle>; ink: StyleProp<TextStyle>; words: (s: string) => string; onJump?: (id: string) => void }) {
  const on = useMoodSetOn('hush'); const mo = useMotion('hush.mood_press');
  const parent = useChat(st => (q.id ? (st.msgs as any)[cid]?.find((m: any) => m.id === q.id) : undefined));
  const hushed = useHushed(parent?.effect, q.id ?? '', parent?.from === 'me');
  useMoodCss(on);
  if (!on) return <View style={box}><Text style={ink} numberOfLines={2}>{words(q.text)}</Text></View>;
  if (parent?.deleted) return <View style={box}><Text style={[ink, { fontStyle: 'italic' }]}>{$t('app.chat.SendFx.removed', 'Message removed')}</Text></View>;
  const ex = excerpt(q.text);
  const line = <Text style={ink} numberOfLines={2}><MoodLine s={ex} hushed={hushed} size={16} /></Text>;
  if (!q.id || !parent || !onJump) return <View style={box}>{line}</View>;
  const id = q.id;
  return <PressScale scaleTo={mo ? 0.97 : 1} onPress={() => { onJump(id); setTimeout(() => shakeMsg(id), 350); }} accessibilityRole="button"
    accessibilityLabel={`${$t('app.chat.SendFx.go_quote', 'Go to the message')}: ${hushed ? $t('app.chat.MoodText.hidden_message', 'Hidden message') : moodPlain(ex)}`} style={box} {...hover('quote')}>{line}</PressScale>;
}

const s = liveSheet(() => StyleSheet.create({
  bar: { marginBottom: 6 },
  barIn: { gap: 6, paddingVertical: 2, paddingHorizontal: 2 },
  chip: { minHeight: 44, paddingHorizontal: vsp(12), borderRadius: 22, flexDirection: 'row', alignItems: 'center', gap: 6, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line },
  chipOn: { backgroundColor: C.violet, borderColor: C.violet },
  chipT: { flexShrink: 1, fontWeight: '700', color: C.ink, fontSize: vfs(13) },
  chipTOn: { color: C.white },
  note: { color: C.inkSoft, fontSize: vfs(12), marginTop: 4, marginHorizontal: 4 },
  halo: { position: 'absolute', top: -8, left: -8, right: -8, bottom: -8, borderRadius: 26 },
  ring: { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, borderRadius: 18, borderWidth: 2 },
  post: { position: 'absolute', top: -3, left: -3, right: -3, bottom: -3, borderRadius: 21, borderWidth: 3, borderColor: 'rgba(255,176,32,.25)' },
  postIn: { flex: 1, borderRadius: 18, borderWidth: 1, borderColor: C.warn },
  quick: { width: 44, height: 44, alignItems: 'center', justifyContent: 'center' },
  grp: { alignSelf: 'center', color: C.inkSoft, fontSize: vfs(11), fontWeight: '800', textTransform: 'uppercase', marginLeft: 6 },
  peek: { alignItems: 'center', paddingVertical: 10 },
  peekBub: { backgroundColor: C.violet, borderRadius: 20, paddingHorizontal: vsp(14), paddingVertical: vsp(10), maxWidth: 280 },
  peekT: { color: C.white, fontSize: vfs(15), lineHeight: 21, fontWeight: '500' },
  stage: { alignItems: 'center', justifyContent: 'center', padding: 24 },
  stageBub: { backgroundColor: C.violet, borderRadius: 28, paddingHorizontal: 22, paddingVertical: 16, maxWidth: 340 },
  stageT: { color: C.white, fontSize: vfs(15) * 2, lineHeight: 42, fontWeight: '500', textAlign: 'center' },
  sr: { position: 'absolute', width: 1, height: 1, opacity: 0, overflow: 'hidden' },
}));
