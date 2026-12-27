// Hush "night letter" look (owner 19 Dec 2026: "DESIGN APPROVED — START DEVELOPMENT", designs C-hush and D-hush).
// features.hushNight is ON by default (owner 19 Dec); admin turns it off to bring the old look back.
// Only the look changes: the same chats, the same actions and the same server calls as the screens that use it.
import { useLowEdge } from '../../lib/lowEdge';
import { t as $t } from '../../lib/config';
import { vfs, vsp } from '../../theme/tokens';
import React from 'react';
import { Pressable, ScrollView, Text, View, useWindowDimensions } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { MoModal } from '../../lib/motion';
import { LinearGradient } from 'expo-linear-gradient';
import Svg, { Circle, Rect } from 'react-native-svg';
import { useConfig } from '../../lib/config';
import { isDark } from '../../theme/appearance';
import { ChatIcon, ChatIconName } from '../ChatIcon';
import { loopWorn, skyColors } from '../../theme/skyline';

const VIOLET = {
  violet: '#6A4DFF', violet2: '#9B7BFF', deep: '#3A22B8', blue: '#2F6BFF', sun: '#FFB21E', coral: '#FF6A4D', rose: '#FF8FB3',
  light: { bg: '#F8F6FF', ink: '#120F2E', soft: '#6A6790', card: '#FFFFFF', tint: '#EFEAFF', line: '#E6E0FB' },
  dark: { bg: '#0B0920', ink: '#F1EEFF', soft: '#A9A4D3', card: '#16123A', tint: '#1C1746', line: '#2A2458' },
};
/** The LoopVib look (features.loopLook): the same places in the look's blue, white words on it 4.8:1 or more. */
const loopPal = (mode: 'light' | 'dark') => { const c = skyColors('hush', mode); return { bg: c.bg, ink: c.ink, soft: c.inkSoft, card: c.surface, tint: c.surface2, line: c.line }; };
const BLUE = { ...VIOLET, violet: '#2A66FA', violet2: '#2A66FA', deep: '#143A9E', get light() { return loopPal('light'); }, get dark() { return loopPal('dark'); } };
export const nightInk = () => (loopWorn() ? BLUE : VIOLET);
export type NightPal = typeof VIOLET.light & { dark: boolean };

/** The approved look is the default (owner 19 Dec: "the real app still looks old"); admin can turn hushNight off to get the old look back. */
export function useNight(): NightPal | null {
  const on = useConfig(s => (s.cfg.features as any)?.hushNight !== false);
  if (!on) return null;
  const dark = isDark('chat');
  return { ...(dark ? nightInk().dark : nightInk().light), dark };
}

/** The LoopVib mark the owner chose on 19 Dec: a sun in an open ring, on the blue tile. Decorative: "Hush" is written beside it. */
export function SunMark({ size = 34 }: { size?: number }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 64 64" accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
      <Rect width={64} height={64} rx={16} fill={nightInk().blue} />
      <Circle cx={32} cy={32} r={18} fill="none" stroke="#fff" strokeWidth={6.5} strokeLinecap="round" strokeDasharray="86 27" transform="rotate(-20 32 32)" />
      <Circle cx={32} cy={32} r={7.5} fill={nightInk().sun} />
    </Svg>
  );
}

/** The violet glow behind the top of a Hush page. */
export function Aurora({ height = 330 }: { height?: number }) {
  return (
    <View pointerEvents="none" style={{ position: 'absolute', top: 0, left: 0, right: 0, height, overflow: 'hidden' }}>
      <LinearGradient colors={[nightInk().violet2, nightInk().violet, nightInk().deep]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ position: 'absolute', inset: 0 } as any} />
      {loopWorn() ? null : <LinearGradient colors={['#FF8FB366', '#FF8FB300']} start={{ x: 1, y: 0 }} end={{ x: 0.4, y: 0.6 }} style={{ position: 'absolute', inset: 0 } as any} />}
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
      {online ? <View style={{ position: 'absolute', right: -2, bottom: -2, width: size * 0.27, height: size * 0.27, borderRadius: 99, backgroundColor: nightInk().blue, borderWidth: 3, borderColor: '#fff' }} /> : null}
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
  const { width } = useWindowDimensions(); const low = useLowEdge(10);
  const run = (a: SheetAction) => { onClose(); setTimeout(a.onPress, 180); };
  return (
    <MoModal visible={open} transparent animationType="slide" onRequestClose={onClose} statusBarTranslucent>
      <Pressable style={{ flex: 1, backgroundColor: '#0C0828AA' }} onPress={onClose} accessibilityRole="button" accessibilityLabel={$t("app.chat.night.NightKit.close", "Close")} />
      <View accessibilityViewIsModal style={{ position: 'absolute', left: 10, right: 10, bottom: low, backgroundColor: pal.card, borderRadius: 32, paddingHorizontal: vsp(16), paddingTop: vsp(10), paddingBottom: vsp(18), maxWidth: 560, alignSelf: 'center', width: Math.min(width - 20, 560) }}>
        <View style={{ width: 40, height: 5, borderRadius: 3, backgroundColor: pal.tint, alignSelf: 'center', marginBottom: vsp(12) }} />
        {head}
        {big.length ? <View style={{ flexDirection: 'row', gap: vsp(8), marginVertical: 8 }}>{big.slice(0, 4).map(a => (
          <Pressable key={a.label} onPress={() => run(a)} accessibilityRole="button" accessibilityLabel={a.label}
            style={({ pressed }) => ({ flex: 1, borderRadius: 20, paddingVertical: vsp(14), alignItems: 'center', gap: vsp(7), backgroundColor: pal.tint, opacity: pressed ? 0.8 : 1 })}>
            <ChatIcon name={a.icon} size={22} color={nightInk().violet} />
            <Text style={{ color: pal.ink, fontWeight: '700', fontSize: vfs(12) }} numberOfLines={1}>{a.label}</Text>
          </Pressable>))}</View> : null}
        {rows.map(a => (
          <Pressable key={a.label} onPress={() => run(a)} accessibilityRole="button" style={({ pressed }) => ({ flexDirection: 'row', alignItems: 'center', gap: vsp(12), paddingVertical: vsp(13), paddingHorizontal: vsp(6), borderRadius: 16, backgroundColor: pressed ? pal.tint : 'transparent' })}>
            <ChatIcon name={a.icon} size={21} color={a.danger ? nightInk().coral : nightInk().violet} />
            <Text style={{ color: a.danger ? nightInk().coral : pal.ink, fontWeight: '600', fontSize: vfs(15), flex: 1 }}>{a.label}</Text>
            {a.note ? <Text style={{ flexShrink: 1, color: pal.soft, fontSize: vfs(12) }}>{a.note}</Text> : null}
          </Pressable>))}
      </View>
    </MoModal>
  );
}

/** Top of the Hush chat list (design C-hush 2): sky, logo, a greeting, the people you talk to most and pinned chats.
 *  It sits inside CScreen's padding, so it reaches out to the edges by that padding. Tapping a face or tile opens that chat. */
export function NightTop({ title, sub, right, faces, pinned, onOpen }: {
  title: string; sub?: string; right?: React.ReactNode;
  faces: { id: string; name: string; seed?: string; online?: boolean }[];
  pinned: { id: string; name: string; seed?: string; line?: string }[];
  onOpen: (id: string) => void;
}) {
  const ins = useSafeAreaInsets(); const pad = vsp(18); /* CScreen's side padding */ const lift = ins.top + 8;
  return (
    <View style={{ marginHorizontal: -pad, marginTop: -lift, paddingTop: lift, paddingHorizontal: pad, paddingBottom: vsp(18), marginBottom: vsp(14), borderBottomLeftRadius: 32, borderBottomRightRadius: 32, overflow: 'hidden' }}>
      <Aurora height={600} />
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: vsp(10) }}>
        <SunMark size={34} />
        <View style={{ flex: 1 }} />
        {right}
      </View>
      {/* 21 Dec: title on its own row under the buttons, so a 360 dp phone never squeezes it to one letter a line */}
      <View style={{ marginTop: vsp(10) }}>
        <Text accessibilityRole="header" numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.7} style={{ color: '#fff', fontSize: vfs(28), fontWeight: '800', letterSpacing: -0.5 }}>{title}</Text>
        {sub ? <Text numberOfLines={2} style={{ color: '#ffffffcc', fontSize: vfs(13), fontWeight: '600' }}>{sub}</Text> : null}
      </View>
      {faces.length ? <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginTop: vsp(16) }} contentContainerStyle={{ gap: vsp(14) }}>
        {faces.map(f => <Pressable key={f.id} onPress={() => onOpen(f.id)} accessibilityRole="button" accessibilityLabel={f.name} style={{ alignItems: 'center', width: 62 }}>
          <View style={{ padding: vsp(3), borderRadius: 24, borderWidth: 2, borderColor: nightInk().sun }}><NightFace name={f.name} seed={f.seed} size={50} online={f.online} /></View>
          <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={{ color: '#fff', fontSize: vfs(12), marginTop: vsp(5), fontWeight: '600' }}>{f.name.split(' ')[0]}</Text>
        </Pressable>)}
      </ScrollView> : null}
      {pinned.length ? <View style={{ flexDirection: 'row', gap: vsp(10), marginTop: vsp(14) }}>
        {pinned.slice(0, 3).map(p => <Pressable key={p.id} onPress={() => onOpen(p.id)} accessibilityRole="button" accessibilityLabel={p.name}
          style={{ flex: 1, backgroundColor: '#ffffff24', borderColor: '#ffffff40', borderWidth: 1, borderRadius: 20, padding: vsp(10) }}>
          <NightFace name={p.name} seed={p.seed} size={34} />
          <Text numberOfLines={1} style={{ color: '#fff', fontWeight: '700', marginTop: vsp(6) }}>{p.name}</Text>
          {p.line ? <Text numberOfLines={1} style={{ color: '#ffffffb3', fontSize: vfs(12) }}>{p.line}</Text> : null}
        </Pressable>)}
      </View> : null}
    </View>
  );
}

/** The header of every Hush page in the approved look: a sky band out to the edges, a glass back button, white title. */
/** Owner 20 Dec: icon buttons on the night band all wear the same glass, like the back button. */
export const OnBand = React.createContext(false);
export function NightBand({ title, sub, mark, right, onBack, logo, onLongPress }: { title: string; sub?: string; mark?: React.ReactNode; right?: React.ReactNode; onBack?: () => void; logo?: boolean; onLongPress?: () => void }) {
  const ins = useSafeAreaInsets(); const pad = vsp(18); /* CScreen's side padding */ const lift = ins.top + 8;
  return (
    <View style={{ marginHorizontal: -pad, marginTop: -lift, paddingTop: lift + 6, paddingHorizontal: pad, paddingBottom: vsp(18), marginBottom: vsp(16), borderBottomLeftRadius: 32, borderBottomRightRadius: 32, overflow: 'hidden' }}>
      <Aurora height={400} />
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: vsp(12), minHeight: 48 }}>
        {onBack ? <Pressable onPress={onBack} accessibilityRole="button" accessibilityLabel={$t("app.chat.night.NightKit.back", "Back")} hitSlop={4} style={({ pressed }) => ({ width: 40, height: 40, borderRadius: 20, alignItems: 'center', justifyContent: 'center', backgroundColor: '#ffffff2e', borderWidth: 1, borderColor: '#ffffff47', opacity: pressed ? 0.7 : 1 })}><ChatIcon name="back" size={18} color="#fff" /></Pressable> : logo ? <SunMark size={34} /> : null}
        {!right ? <>
        <Pressable accessibilityRole="button" disabled={!onLongPress} onLongPress={onLongPress} style={{ flex: 1, minWidth: 120, minHeight: 44, justifyContent: 'center' }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: vsp(5) }}><Text accessibilityRole="header" numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.7} style={{ color: '#fff', fontSize: logo ? 28 : 22, fontWeight: '800', letterSpacing: -0.4, flexShrink: 1 }}>{title}</Text>{mark}</View>
          {sub ? <Text numberOfLines={2} style={{ color: '#ffffffcc', fontSize: vfs(13), fontWeight: '600' }}>{sub}</Text> : null}
        </Pressable>
        </> : null}
        {right ? <OnBand.Provider value><View style={{ flex: 1, minWidth: 0, flexDirection: 'row', alignItems: 'center', justifyContent: 'flex-end', gap: vsp(8) }}>{right}</View></OnBand.Provider> : null}
      </View>
      {/* 21 Dec: the title sits under the buttons when there are any, so a narrow phone (360 dp) never squeezes it to one letter a line */}
      {right ? <View style={{ marginTop: vsp(10) }}><Pressable accessibilityRole="button" disabled={!onLongPress} onLongPress={onLongPress} style={{ flex: 1, minHeight: 44, justifyContent: 'center' }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: vsp(5) }}><Text accessibilityRole="header" numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.7} style={{ color: '#fff', fontSize: logo ? 28 : 22, fontWeight: '800', letterSpacing: -0.4, flexShrink: 1 }}>{title}</Text>{mark}</View>
          {sub ? <Text numberOfLines={2} style={{ color: '#ffffffcc', fontSize: vfs(13), fontWeight: '600' }}>{sub}</Text> : null}
        </Pressable></View> : null}
    </View>
  );
}
