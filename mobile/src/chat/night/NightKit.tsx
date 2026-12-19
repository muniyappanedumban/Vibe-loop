// Hush "night letter" look (owner 19 Dec 2026: "DESIGN APPROVED — START DEVELOPMENT", designs C-hush and D-hush).
// Behind features.hushNight (OFF): with it off nothing here is drawn and Hush looks exactly as before.
// Only the look changes: the same chats, the same actions and the same server calls as the screens that use it.
import React from 'react';
import { Pressable, Text, View, useWindowDimensions } from 'react-native';
import { MoModal } from '../../lib/motion';
import { LinearGradient } from 'expo-linear-gradient';
import Svg, { Circle, Rect } from 'react-native-svg';
import { useSwitch } from '../../lib/config';
import { isDark } from '../../theme/appearance';
import { ChatIcon, ChatIconName } from '../ChatIcon';

export const NIGHT = {
  violet: '#6A4DFF', violet2: '#9B7BFF', deep: '#3A22B8', blue: '#2F6BFF', sun: '#FFB21E', coral: '#FF6A4D', rose: '#FF8FB3',
  light: { bg: '#F8F6FF', ink: '#120F2E', soft: '#6A6790', card: '#FFFFFF', tint: '#EFEAFF', line: '#E6E0FB' },
  dark: { bg: '#0B0920', ink: '#F1EEFF', soft: '#A9A4D3', card: '#16123A', tint: '#1C1746', line: '#2A2458' },
};
export type NightPal = typeof NIGHT.light & { dark: boolean };

/** The palette when the switch is on, else null (callers keep their old look). */
export function useNight(): NightPal | null {
  const on = useSwitch('hushNight');
  if (!on) return null;
  const dark = isDark('chat');
  return { ...(dark ? NIGHT.dark : NIGHT.light), dark };
}

/** The LoopVib mark the owner chose on 19 Dec: a sun in an open ring, on the blue tile. Decorative: "Hush" is written beside it. */
export function SunMark({ size = 34 }: { size?: number }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 64 64" accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
      <Rect width={64} height={64} rx={16} fill={NIGHT.blue} />
      <Circle cx={32} cy={32} r={18} fill="none" stroke="#fff" strokeWidth={6.5} strokeLinecap="round" strokeDasharray="86 27" transform="rotate(-20 32 32)" />
      <Circle cx={32} cy={32} r={7.5} fill={NIGHT.sun} />
    </Svg>
  );
}

/** The violet glow behind the top of a Hush page. */
export function Aurora({ height = 330 }: { height?: number }) {
  return (
    <View pointerEvents="none" style={{ position: 'absolute', top: 0, left: 0, right: 0, height, overflow: 'hidden' }}>
      <LinearGradient colors={[NIGHT.violet2, NIGHT.violet, NIGHT.deep]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ position: 'absolute', inset: 0 } as any} />
      <LinearGradient colors={['#FF8FB366', '#FF8FB300']} start={{ x: 1, y: 0 }} end={{ x: 0.4, y: 0.6 }} style={{ position: 'absolute', inset: 0 } as any} />
      <LinearGradient colors={['#2F6BFF00', '#2F6BFF55']} start={{ x: 0, y: 0.3 }} end={{ x: 0.6, y: 1 }} style={{ position: 'absolute', inset: 0 } as any} />
    </View>
  );
}

const HUES: [number, number][] = [[265, 295], [20, 350], [205, 235], [330, 10], [190, 215], [45, 20], [290, 320], [225, 255]];
const hueOf = (seed: string) => { let h = 0; for (const ch of seed) h = (h * 31 + ch.charCodeAt(0)) >>> 0; return HUES[h % HUES.length]; };

/** Square-round face of Hush: the first letter on a colour that stays the same for one person. */
export function NightFace({ name, seed, size = 52, online }: { name: string; seed?: string; size?: number; online?: boolean }) {
  const [a, b] = hueOf(seed ?? name);
  return (
    <View style={{ width: size, height: size }}>
      <LinearGradient colors={[`hsl(${a}, 78%, 66%)`, `hsl(${b}, 70%, 46%)`]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }}
        style={{ width: size, height: size, borderRadius: size * 0.35, alignItems: 'center', justifyContent: 'center' }}>
        <Text style={{ color: '#fff', fontWeight: '800', fontSize: size * 0.37 }}>{(name.trim()[0] ?? '?').toUpperCase()}</Text>
      </LinearGradient>
      {online ? <View style={{ position: 'absolute', right: -2, bottom: -2, width: size * 0.27, height: size * 0.27, borderRadius: 99, backgroundColor: NIGHT.blue, borderWidth: 3, borderColor: '#fff' }} /> : null}
    </View>
  );
}

/** A glass button on the aurora. */
export function GlassBtn({ icon, label, onPress }: { icon: ChatIconName; label: string; onPress: () => void }) {
  return (
    <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={label} hitSlop={4}
      style={({ pressed }) => ({ width: 44, height: 44, borderRadius: 15, alignItems: 'center', justifyContent: 'center', backgroundColor: '#FFFFFF24', borderWidth: 1, borderColor: '#FFFFFF38', transform: [{ scale: pressed ? 0.96 : 1 }] })}>
      <ChatIcon name={icon} size={21} color="#fff" />
    </Pressable>
  );
}

export type SheetAction = { icon: ChatIconName; label: string; onPress: () => void; danger?: boolean; note?: string };

/** The short sheet: up to four big actions, then a few rows. Everything else stays one tap away ("Chat info"). */
export function NightSheet({ open, onClose, head, big, rows, pal }: { open: boolean; onClose: () => void; head?: React.ReactNode; big: SheetAction[]; rows: SheetAction[]; pal: NightPal }) {
  const { width } = useWindowDimensions();
  const run = (a: SheetAction) => { onClose(); setTimeout(a.onPress, 180); };
  return (
    <MoModal visible={open} transparent animationType="slide" onRequestClose={onClose} statusBarTranslucent>
      <Pressable style={{ flex: 1, backgroundColor: '#0C0828AA' }} onPress={onClose} accessibilityRole="button" accessibilityLabel="Close" />
      <View accessibilityViewIsModal style={{ position: 'absolute', left: 10, right: 10, bottom: 10, backgroundColor: pal.card, borderRadius: 32, paddingHorizontal: 16, paddingTop: 10, paddingBottom: 18, maxWidth: 560, alignSelf: 'center', width: Math.min(width - 20, 560) }}>
        <View style={{ width: 40, height: 5, borderRadius: 3, backgroundColor: pal.tint, alignSelf: 'center', marginBottom: 12 }} />
        {head}
        {big.length ? <View style={{ flexDirection: 'row', gap: 8, marginVertical: 8 }}>{big.slice(0, 4).map(a => (
          <Pressable key={a.label} onPress={() => run(a)} accessibilityRole="button" accessibilityLabel={a.label}
            style={({ pressed }) => ({ flex: 1, borderRadius: 20, paddingVertical: 14, alignItems: 'center', gap: 7, backgroundColor: pal.tint, opacity: pressed ? 0.8 : 1 })}>
            <ChatIcon name={a.icon} size={22} color={NIGHT.violet} />
            <Text style={{ color: pal.ink, fontWeight: '700', fontSize: 12 }} numberOfLines={1}>{a.label}</Text>
          </Pressable>))}</View> : null}
        {rows.map(a => (
          <Pressable key={a.label} onPress={() => run(a)} accessibilityRole="button" style={({ pressed }) => ({ flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 13, paddingHorizontal: 6, borderRadius: 16, backgroundColor: pressed ? pal.tint : 'transparent' })}>
            <ChatIcon name={a.icon} size={21} color={a.danger ? NIGHT.coral : NIGHT.violet} />
            <Text style={{ color: a.danger ? NIGHT.coral : pal.ink, fontWeight: '600', fontSize: 15, flex: 1 }}>{a.label}</Text>
            {a.note ? <Text style={{ color: pal.soft, fontSize: 12 }}>{a.note}</Text> : null}
          </Pressable>))}
      </View>
    </MoModal>
  );
}
