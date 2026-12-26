// LoopVib Chat send effects, the hide group (owner 26 Dec; features.chatSendFx, OFF, each effect OFF until the admin switches it on):
// foggy (wipe the mist), scratch_ticket (rub off the silver), candle_read (drag a flame under the words), mirror_note (tap to turn it round),
// ribbon_box (pull the bow) and two_thumbs (hold with two fingers). Every one also opens with a single tap or the screen reader's activate, and
// with Reduce Motion or "Less motion" (motion place hush.mood_press) it is a plain "Hidden message" button. Opened stays opened on this phone
// (chat/fxOpenedStore). The sender's own bubble has no veil: the words and one small line, "Hidden until they open it".
// The words say hidden, never private: the message is stored like any other. two_thumbs: the chat's live channel only carries "typing" on or
// off, not a press from the other person, so it opens while the reader holds it with two fingers (one person), not "both of you together".
import React, { useEffect, useRef, useState } from 'react';
import { Animated, Easing, PanResponder, Platform, Pressable, StyleSheet, Text, View } from 'react-native';
import Svg, { Circle, Path } from 'react-native-svg';
import { t as $t } from '../lib/config';
import { useMotion } from '../lib/motion';
import { C, vfs } from '../theme/tokens';
import { liveSheet } from '../theme/liveSheet';
import { DUR } from '../theme/motionTokens';
import { isHideFx, type EffectId } from '../lib/moodSet';
import { useMoodGates, useSendFxOn } from '../lib/moodGates';
import { cellAt, clearedShare, isOpened, onOpened, OPEN_SHARE, openHushed, wipe } from '../lib/sendFxRule';
import { MoodEmoji } from '../components/MoodEmoji';

const ND = Platform.OS !== 'web';
const HUSH_TOK = ':hush-slate-plain:';

function useOpened(id: string): boolean {
  const [o, setO] = useState(() => isOpened(id));
  useEffect(() => { setO(isOpened(id)); return onOpened(() => setO(isOpened(id))); }, [id]);
  return o;
}
/** A message sent with a hide-group effect that is switched on (shown hidden to the reader; the sender sees the words and a small line). */
export function useHideFx(fx: unknown): boolean {
  const on = useSendFxOn('hush'); const g = useMoodGates();
  return on && isHideFx(fx) && g.effectsOn.includes(fx as string);
}
/** Whether a message of the hide group is still hidden here (the bubble is then not one button: the veil inside is). Never my own: I see my words. */
export function useHushed(fx: unknown, id: string, mine = false): boolean {
  const hide = useHideFx(fx); const o = useOpened(id);
  return hide && !mine && !o;
}

type VeilProps = { fx: EffectId; id: string; text: string; ink: string; children: React.ReactNode };
/** The words, kept for size, never read out or touched while hidden. */
const Under = ({ children, style }: { children: React.ReactNode; style?: any }) => <View importantForAccessibility="no-hide-descendants" accessibilityElementsHidden pointerEvents="none" style={style}>{children}</View>;

/** One veil for the six. The tap, the screen reader's activate and the gesture all end in openHushed(id). */
export function HideVeil({ fx, id, text, ink, children }: VeilProps) {
  const mo = useMotion('hush.mood_press');
  const open = () => openHushed(id);
  const a11y = {
    accessibilityRole: 'button' as const, accessibilityLabel: $t('app.chat.SendFx.hidden_a11y', 'Hidden message. Double tap to reveal'),
    accessibilityActions: [{ name: 'activate' as const }], onAccessibilityAction: (e: any) => { if (e.nativeEvent.actionName === 'activate') open(); },
  };
  if (!mo) return <Pressable onPress={open} {...a11y} style={s.plain}>
    <Under style={{ opacity: 0 }}>{children}</Under>
    <View pointerEvents="none" style={s.lbl}><MoodEmoji tok={HUSH_TOK} size={22} hidden /><Text style={[s.lblT, { color: ink }]}>{$t('app.chat.SendFx.tap_show', 'Hidden message · Tap to show')}</Text></View>
  </Pressable>;
  const p = { ink, open, a11y, children, text };
  switch (fx) {
    case 'foggy': return <Wipe kind="fog" {...p} />;
    case 'scratch_ticket': return <Wipe kind="silver" {...p} />;
    case 'candle_read': return <Wipe kind="candle" {...p} />;
    case 'mirror_note': return <Mirror {...p} />;
    case 'ribbon_box': return <Ribbon {...p} />;
    default: return <Thumbs {...p} />;
  }
}
type P = { ink: string; open: () => void; a11y: any; children: React.ReactNode; text: string };

// ---------------------------------------------------------------- foggy, scratch_ticket, candle_read: a grid of covers the finger clears
const GRID = { fog: [8, 3], silver: [8, 3], candle: [10, 1] } as const;
function Wipe({ kind, open, a11y, children }: P & { kind: 'fog' | 'silver' | 'candle' }) {
  const [cols, rows] = GRID[kind];
  const [cl, setCl] = useState<boolean[]>(() => Array(cols * rows).fill(false));
  const box = useRef({ w: 0, h: 0, x: 0, y: 0 }); const ref = useRef<React.ComponentRef<typeof View>>(null); const done = useRef(false);
  const flame = useRef(new Animated.Value(0)).current;
  const at = (px: number, py: number) => {
    const x = px - box.current.x, y = kind === 'candle' ? box.current.h / 2 : py - box.current.y;
    if (kind === 'candle') flame.setValue(Math.max(0, Math.min(box.current.w - 18, x - 9)));
    setCl(c => { const n = wipe(c, cellAt(x, y, box.current.w, box.current.h, cols, rows), cols); if (!done.current && clearedShare(n) >= (kind === 'candle' ? 0.7 : OPEN_SHARE)) { done.current = true; setTimeout(open, 160); } return n; });
  };
  const measure = () => ref.current?.measure?.((_x: number, _y: number, w: number, h: number, px: number, py: number) => { box.current = { w, h, x: px, y: py }; });
  const pan = useRef(PanResponder.create({
    onStartShouldSetPanResponder: () => false,
    onMoveShouldSetPanResponder: (_e, g) => Math.abs(g.dx) + Math.abs(g.dy) > 4,
    onPanResponderTerminationRequest: () => false,
    onPanResponderGrant: e => { measure(); at(e.nativeEvent.pageX, e.nativeEvent.pageY); },
    onPanResponderMove: e => at(e.nativeEvent.pageX, e.nativeEvent.pageY),
  })).current;
  const share = clearedShare(cl);
  const word = kind === 'fog' ? $t('app.chat.SendFx.wipe', 'Wipe to read') : kind === 'silver' ? $t('app.chat.SendFx.scratch', 'Scratch to read') : $t('app.chat.SendFx.flame', 'Slide the flame under the words');
  return <Pressable onPress={open} {...a11y} accessibilityHint={word}>
    <View ref={ref} onLayout={measure} {...pan.panHandlers} style={s.veil}>
      <Under>{children}</Under>
      <View pointerEvents="none" style={[StyleSheet.absoluteFill, s.grid]}>
        {cl.map((c, k) => <View key={k} style={{ width: `${100 / cols}%`, height: `${100 / rows}%`, opacity: c ? 0 : 1, backgroundColor: kind === 'fog' ? 'rgba(214,226,234,.97)' : kind === 'silver' ? ((k + Math.floor(k / cols)) % 2 ? '#c3c3cc' : '#b4b4bf') : '#1c120d' }} />)}
      </View>
      {kind === 'candle' ? <Animated.View pointerEvents="none" style={[s.flame, { transform: [{ translateX: flame }] }]}>
        <Svg width={18} height={26} viewBox="0 0 18 26"><Path d="M9 1C12 7 16 10 16 16a7 7 0 0 1-14 0C2 11 6 9 9 1z" fill="#ffb347" /><Path d="M9 10c2 3 3 4 3 7a3 3 0 0 1-6 0c0-2 1-4 3-7z" fill="#fff3c4" /></Svg>
      </Animated.View> : null}
      {share < 0.25 ? <View pointerEvents="none" style={s.lbl}><Text style={[s.lblT, { color: kind === 'candle' ? '#ffd9a0' : '#2d3a45' }]}>{word}</Text></View> : null}
    </View>
  </Pressable>;
}

// ---------------------------------------------------------------- mirror_note: written backwards, a tap turns it round
function Mirror({ open, a11y, children }: P) {
  const v = useRef(new Animated.Value(0)).current; const [turning, setTurning] = useState(false);
  const go = () => { if (turning) return; setTurning(true); Animated.timing(v, { toValue: 1, duration: DUR.gentle, easing: Easing.inOut(Easing.cubic), useNativeDriver: ND }).start(() => open()); };
  return <Pressable onPress={go} {...a11y} accessibilityHint={$t('app.chat.SendFx.turn', 'Tap to turn it round')} style={s.veil}>
    <Animated.View style={{ transform: [{ perspective: 600 }, { rotateY: v.interpolate({ inputRange: [0, 1], outputRange: ['180deg', '360deg'] }) }] }}><Under>{children}</Under></Animated.View>
    {!turning ? <Text style={s.hint}>{$t('app.chat.SendFx.turn', 'Tap to turn it round')}</Text> : null}
  </Pressable>;
}

// ---------------------------------------------------------------- ribbon_box: pull the bow and the lid pops off
function Ribbon({ open, a11y, children }: P) {
  const lid = useRef(new Animated.Value(0)).current; const pull = useRef(new Animated.ValueXY()).current; const gone = useRef(false);
  const pop = () => { if (gone.current) return; gone.current = true; Animated.timing(lid, { toValue: 1, duration: DUR.calm, easing: Easing.out(Easing.cubic), useNativeDriver: ND }).start(() => open()); };
  const pan = useRef(PanResponder.create({
    onStartShouldSetPanResponder: () => false,
    onMoveShouldSetPanResponder: (_e, g) => Math.abs(g.dx) + Math.abs(g.dy) > 4,
    onPanResponderTerminationRequest: () => false,
    onPanResponderMove: (_e, g) => pull.setValue({ x: g.dx * 0.4, y: g.dy * 0.4 }),
    onPanResponderRelease: (_e, g) => { if (Math.hypot(g.dx, g.dy) > 40) pop(); else Animated.spring(pull, { toValue: { x: 0, y: 0 }, useNativeDriver: ND }).start(); },
  })).current;
  const i = (o: any[]) => lid.interpolate({ inputRange: [0, 1], outputRange: o });
  return <Pressable onPress={pop} {...a11y} accessibilityHint={$t('app.chat.SendFx.bow', 'Pull the bow to open')}>
    <View {...pan.panHandlers} style={s.veil}>
      <Under style={{ opacity: 0 }}>{children}</Under>
      <Animated.View pointerEvents="none" style={[StyleSheet.absoluteFill, s.box, { opacity: i([1, 0]) }]}><View style={s.bandV} /><View style={s.bandH} /></Animated.View>
      <Animated.View pointerEvents="none" style={[s.lid, { opacity: i([1, 0]), transform: [{ translateY: i([0, -40]) }, { rotate: i(['0deg', '-25deg']) }] }]}>
        <Animated.View style={{ transform: pull.getTranslateTransform() }}>
          <Svg width={40} height={22} viewBox="0 0 40 22"><Path d="M20 11C14 1 4 2 5 9s10 4 15 2zM20 11c6-10 16-9 15-2s-10 4-15 2z" fill="#ffd23f" stroke="#c99400" strokeWidth={1.5} /><Circle cx={20} cy={11} r={4} fill="#ffb000" /></Svg>
        </Animated.View>
      </Animated.View>
    </View>
  </Pressable>;
}

// ---------------------------------------------------------------- two_thumbs: hold with two fingers until the ring fills
function Thumbs({ open, a11y, children }: P) {
  const v = useRef(new Animated.Value(0)).current; const run = useRef<Animated.CompositeAnimation | null>(null);
  const touches = (e: any) => {
    const n = e.nativeEvent.touches?.length ?? 0;
    if (n >= 2 && !run.current) { run.current = Animated.timing(v, { toValue: 1, duration: DUR.gentle, easing: Easing.linear, useNativeDriver: ND }); run.current.start(({ finished }) => { if (finished) open(); }); }
    if (n < 2 && run.current) { run.current.stop(); run.current = null; Animated.timing(v, { toValue: 0, duration: DUR.micro, useNativeDriver: ND }).start(); }
  };
  return <Pressable onPress={open} {...a11y} accessibilityHint={$t('app.chat.SendFx.thumbs', 'Hold it with two fingers to open')}>
    <View onTouchStart={touches} onTouchMove={touches} onTouchEnd={touches} onTouchCancel={touches} style={[s.veil, s.thumbs]}>
      <Under style={{ opacity: 0 }}>{children}</Under>
      <View pointerEvents="none" style={[StyleSheet.absoluteFill, s.thumbRow]}>
        {[0, 1].map(k => <Svg key={k} width={30} height={30} viewBox="0 0 30 30"><Circle cx={15} cy={15} r={13} fill="rgba(255,255,255,.16)" /><Path d="M9 18a6 6 0 0 1 12 0M11 14a4 4 0 0 1 8 0" stroke="#fff" strokeWidth={1.6} fill="none" strokeLinecap="round" /></Svg>)}
      </View>
      <Animated.View pointerEvents="none" style={[s.thumbBar, { transform: [{ scaleX: v }] }]} />
      <View pointerEvents="none" style={s.lbl}><Text style={[s.lblT, { color: '#fff' }]}>{$t('app.chat.SendFx.thumbs', 'Hold it with two fingers to open')}</Text></View>
    </View>
  </Pressable>;
}

const s = liveSheet(() => StyleSheet.create({
  plain: { minHeight: 44, minWidth: 160, justifyContent: 'center' },
  veil: { minHeight: 44, minWidth: 160, justifyContent: 'center', borderRadius: 12, overflow: 'hidden' },
  grid: { flexDirection: 'row', flexWrap: 'wrap', borderRadius: 12, overflow: 'hidden' },
  lbl: { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6 },
  lblT: { flexShrink: 1, fontWeight: '700', fontSize: vfs(13), textAlign: 'center' },
  hint: { color: C.inkSoft, fontSize: vfs(11), marginTop: 2 },
  flame: { position: 'absolute', left: 0, bottom: -4 },
  box: { backgroundColor: '#ff7a8a', borderRadius: 12 },
  bandV: { position: 'absolute', top: 0, bottom: 0, left: '50%', width: 10, marginLeft: -5, backgroundColor: '#ffd23f' },
  bandH: { position: 'absolute', left: 0, right: 0, top: '50%', height: 8, marginTop: -4, backgroundColor: '#ffd23f' },
  lid: { position: 'absolute', top: -8, left: 0, right: 0, alignItems: 'center' },
  thumbs: { backgroundColor: '#3f2f73' },
  thumbRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: 6 },
  thumbBar: { position: 'absolute', left: 0, right: 0, bottom: 0, height: 3, backgroundColor: '#ffd23f', transformOrigin: 'left' },
}));
