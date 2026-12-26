// One quiet line of help inside a page. It says one thing, offers at most two buttons, and never covers what the person is doing. Closed three times, it stays
// away for good (the person is told, and finds it again under Handy answers > Works by itself).
import React, { useEffect, useRef, useState } from 'react';
import { Animated, Platform, Pressable, Text, View, type ViewStyle } from 'react-native';
import { Icon, type IconName } from '../../components/Icon';
import { t as $t } from '../../lib/config';
import { useReduceMotion } from '../../lib/motion';
import { SKYLINE_MOTION } from '../../theme/motionTokens';
import { useSkyline } from '../../theme/skylineHooks';
import { C, R, S, T } from '../../theme/tokens';
import { closedHandy } from '../store';

const K = 'app.handy.live.';
export type Act = { label: string; on: () => unknown; main?: boolean };
type P = { id: string; big: string; sub?: string; icon?: IconName; acts?: Act[]; side?: 'glow' | 'hush'; dark?: boolean; /** it stays until the page takes it away */ fixed?: boolean; onClose?: () => void; navigation?: any; style?: ViewStyle; children?: React.ReactNode };

export function Strip({ id, big, sub, icon = 'bulb', acts, side = 'glow', dark, fixed, onClose, navigation, style, children }: P) {
  const sky = useSkyline(side), still = useReduceMotion(); const [shut, setShut] = useState(false); const v = useRef(new Animated.Value(still ? 1 : 0)).current;
  useEffect(() => { if (still) { v.setValue(1); return; } const a = Animated.timing(v, { toValue: 1, duration: SKYLINE_MOTION.rise.dur, easing: SKYLINE_MOTION.rise.ease, useNativeDriver: Platform.OS !== 'web' }); a.start(); return () => a.stop(); }, [still]);
  if (shut) return null;
  // On a call the page is always dark; everywhere else the strip wears the look the person chose.
  const ink = dark ? '#fff' : sky?.c.ink ?? C.ink, soft = dark ? '#D6D3FA' : sky?.c.inkSoft ?? C.inkSoft, accent = dark ? '#CFE0FF' : sky?.c.accent ?? C.violet, back = dark ? 'rgba(23,19,59,.95)' : sky?.c.surface2 ?? C.violetSoft;
  const close = () => { setShut(true); void closedHandy(id); onClose?.(); };
  return <Animated.View accessibilityLiveRegion="polite" style={[{ opacity: v, transform: [{ translateY: v.interpolate({ inputRange: [0, 1], outputRange: [8, 0] }) }], backgroundColor: back, borderRadius: sky?.radius.card ?? R.md, paddingLeft: S.md, paddingVertical: S.sm, marginVertical: S.xs }, style]}>
    <View style={{ flexDirection: 'row', alignItems: 'flex-start', gap: S.sm }}>
      <View style={{ paddingTop: S.sm }}><Icon name={icon} size={18} color={accent} /></View>
      <Pressable disabled={!navigation} accessibilityRole={navigation ? 'button' : undefined} accessibilityHint={navigation ? $t(K + 'why', 'Opens the page where you can switch this help off') : undefined} onPress={() => navigation?.navigate('Handy', { sec: id.slice(0, id.indexOf('-')), self: true })} style={{ flex: 1, minWidth: 0, paddingTop: S.xs + 2 }}>
        <Text style={[T.body, { fontWeight: '700', color: ink }]}>{big}</Text>{sub ? <Text style={[T.small, { color: soft }]}>{sub}</Text> : null}</Pressable>
      {fixed ? <View style={{ width: S.md }} /> : <Pressable accessibilityRole="button" accessibilityLabel={$t(K + 'close', 'Close this help')} onPress={close} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}><Icon name="close" size={16} color={soft} /></Pressable>}
    </View>{children ? <View style={{ paddingRight: S.md, paddingTop: S.xs }}>{children}</View> : null}
    {acts?.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, paddingRight: S.md, paddingTop: S.xs }}>{acts.map(a => <Go key={a.label} a={a} accent={accent} ink={ink} dark={dark} on={sky?.c.onAccent} />)}</View> : null}
  </Animated.View>;
}
/** One tap is one action: while it is still working, more taps do nothing. */
function Go({ a, accent, ink, dark, on }: { a: Act; accent: string; ink: string; dark?: boolean; on?: string }) {
  const busy = useRef(false); const press = () => { if (busy.current) return; busy.current = true; let r: unknown; try { r = a.on(); } catch { /* the next tap tries again */ } Promise.resolve(r).catch(() => {}).finally(() => { busy.current = false; }); };
  return <Pressable accessibilityRole="button" onPress={press} style={({ pressed }) => ({ minHeight: 44, justifyContent: 'center', paddingHorizontal: S.lg, borderRadius: 22, backgroundColor: a.main ? accent : 'transparent', borderWidth: a.main ? 0 : 1, borderColor: accent, opacity: pressed ? 0.6 : 1 })}>
    <Text style={[T.small, { fontWeight: '700', color: a.main ? (dark ? '#17133B' : on ?? '#fff') : dark ? ink : accent }]}>{a.label}</Text></Pressable>;
}
