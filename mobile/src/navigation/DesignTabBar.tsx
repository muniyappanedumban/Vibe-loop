// R110 key layouts (vibeloop1 split: Stage, Tiles, Aura by vibeloop7). The Glow tab bar as each design's 29 Nov picture draws it:
// Stage = a floating frosted bar with the app's mark in the middle; Tiles = a slim bar of square tiles on the right edge; Aura = a glass
// dock with the Create orb lifted out of it. Same tabs, same order, same presses as today's bar; only the drawing differs.
import { vfs, vsp } from '../theme/tokens';
import { MarkOr } from '../components/Mark';
import { liveSheet } from '../theme/liveSheet';
import { NAV_MARK } from '../lib/vibemarks';
import React from 'react';
import { Image, View, Pressable, Text, StyleSheet } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Icon, IconName } from '../components/Icon';
import { C, PRISM } from '../theme/tokens';
import { isDark } from '../theme/appearance';
import type { DesignName } from '../theme/designs';
import { t as $t } from '../lib/config';
import { ElevenBar, type BarPal } from './ElevenBar';
import { isEleven } from '../theme/eleven';

export type TabItem = { key: string; name: string; label: string; icon: IconName; focused: boolean; onPress: () => void;
  /** Hush passes its own icon set and unread badge; Glow leaves both out. */ iconEl?: (color: string, size: number) => React.ReactNode; badge?: number };
/** Draw the tab's icon: the module's own icon if given (Hush), else Glow's Icon; plus an unread badge. */
const ico = (it: TabItem, color: string, stroke: number) => <View>{it.iconEl ? it.iconEl(color, 21) : <MarkOr id={NAV_MARK[it.name] ?? 'VL_NAV_MORE'} size={21} state={it.focused ? 'active' : undefined}><Icon name={it.icon} size={21} color={color} duo={false} stroke={stroke} /></MarkOr>}{it.badge ? <View style={{ position: 'absolute', top: -5, right: -8, minWidth: 16, minHeight: 16, borderRadius: 8, backgroundColor: '#D42B33', alignItems: 'center', justifyContent: 'center', paddingHorizontal: vsp(3) }}><Text style={{ color: '#fff', fontSize: vfs(10), fontWeight: '800' }}>{it.badge > 99 ? '99+' : it.badge}</Text></View> : null}</View>;
export { barFor } from '../theme/designLook';

export function DesignTabBar(p: DesignBar) { return isEleven(p.kind) ? <ElevenBar kind={p.kind} items={p.items} pal={p.pal} /> : <SixBar {...p} />; }
type DesignBar = { kind: import('../theme/designLook').BarKind; items: TabItem[]; /** Hush: its own brand colour */ accent?: string; /** Hush: its own colours for the eleven designs' bars */ pal?: BarPal };
function SixBar({ kind, items, accent }: DesignBar) {
  const ins = useSafeAreaInsets(); const dark = isDark();
  const orb = (it: TabItem, size: number) => (
    <Pressable key={it.key} onPress={it.onPress} accessibilityRole="button" accessibilityLabel={$t("app.navigation.DesignTabBar.create", "Create")} style={{ marginTop: kind === 'aura' ? -size / 2 : 0 }}>
      <LinearGradient colors={PRISM as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ width: size, height: size, borderRadius: kind === 'tiles' ? 16 : size / 2.6, overflow: 'hidden', alignItems: 'center', justifyContent: 'center' }}>
        {kind === 'stage' ? <Image source={require('../../assets/android-icon-foreground.png')} style={{ width: size * 1.6, height: size * 1.6 }} accessibilityIgnoresInvertColors />   /* R110 picture: the app's logo in the middle */
          : <Icon name="plus" size={size * 0.42} color="#fff" stroke={2.6} duo={false} />}
      </LinearGradient>
    </Pressable>
  );
  const tab = (it: TabItem, on: string, off: string, extra?: object) => (
    <Pressable key={it.key} onPress={it.onPress} accessibilityRole="tab" accessibilityState={{ selected: it.focused }} aria-selected={it.focused} accessibilityLabel={it.label} style={[s.tab, extra, it.focused && { backgroundColor: on }]}>
      {ico(it, it.focused ? (kind === 'tiles' ? '#12180A' : '#fff') : off, it.focused ? 2.2 : 1.9)}
      {kind !== 'tiles' && it.focused ? <Text style={s.lbl} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{it.label}</Text> : null}
    </Pressable>
  );
  // R110, vibeloop4's three. Saffron: a square edge-to-edge strip, labels always, a saffron bar over the chosen tab.
  // Clean light: a plain flat bar, labels always, the chosen tab in deep blue. Midnight: a floating navy pill, the chosen tab ringed in cyan.
  if (kind === 'saffron' || kind === 'clean') {
    const acc = accent ?? (kind === 'saffron' ? '#C2410C' : '#1D4ED8'); const bg = dark ? (kind === 'saffron' ? '#1C130B' : '#14181F') : '#FFFFFF'; const line = dark ? (kind === 'saffron' ? '#3A2A1C' : '#2A303A') : (kind === 'saffron' ? '#EADBC8' : '#E5E7EB');
    const off = dark ? 'rgba(244,245,250,0.62)' : '#5A6070';
    return <View style={[s.strip, { backgroundColor: bg, borderTopColor: line, paddingBottom: Math.max(ins.bottom, 8) }]} accessibilityRole="tablist" role="tablist">
      {items.map(it => it.name === 'Create' ? <View key={it.key} style={s.stripCell}>{orb(it, 44)}</View>
        : <Pressable key={it.key} onPress={it.onPress} accessibilityRole="tab" accessibilityState={{ selected: it.focused }} aria-selected={it.focused} accessibilityLabel={it.label} style={s.stripCell}>
          {kind === 'saffron' ? <View style={[s.mark, { backgroundColor: it.focused ? acc : 'transparent' }]} /> : null}
          {ico(it, it.focused ? acc : off, it.focused ? 2.2 : 1.8)}
          <Text style={[s.stripLbl, { color: it.focused ? acc : off }]} numberOfLines={1}>{it.label}</Text></Pressable>)}
    </View>;
  }
  if (kind === 'midnight') return (
    <View pointerEvents="box-none" style={[s.wrap, { bottom: Math.max(ins.bottom, 14) + 4 }]} accessibilityRole="tablist" role="tablist">
      <View style={[s.float, { backgroundColor: dark ? 'rgba(14,19,36,0.94)' : 'rgba(14,19,36,0.92)', borderColor: 'rgba(14,116,144,0.55)' }]}>
        {items.map(it => it.name === 'Create' ? orb(it, 50) : tab(it, 'rgba(14,116,144,0.35)', 'rgba(245,246,252,0.62)', it.focused ? { borderWidth: 1.5, borderColor: '#22D3EE' } : undefined))}
      </View>
    </View>
  );
  if (kind === 'tiles') return (
    <View pointerEvents="box-none" style={[s.side, { bottom: Math.max(ins.bottom, 18) + 6 }]} accessibilityRole="tablist" role="tablist">
      <View style={[s.sideBar, { backgroundColor: dark ? '#181A24' : '#FFFFFF' }]}>
        {items.map(it => it.name === 'Create' ? orb(it, 48) : tab(it, '#CFF65B', dark ? 'rgba(244,245,250,0.6)' : '#5A6070', s.sq))}
      </View>
    </View>
  );
  const glass = kind === 'aura' ? (dark ? 'rgba(29,27,54,0.82)' : 'rgba(255,255,255,0.78)') : (dark ? 'rgba(20,23,42,0.9)' : 'rgba(255,255,255,0.92)');
  return (
    <View pointerEvents="box-none" style={[s.wrap, { bottom: Math.max(ins.bottom, 14) + (kind === 'stage' ? 8 : 0) }]} accessibilityRole="tablist" role="tablist">
      <View style={[kind === 'aura' ? s.dock : s.float, { backgroundColor: glass, borderColor: dark ? 'rgba(255,255,255,0.12)' : 'rgba(255,255,255,0.9)' }]}>
        {items.map(it => it.name === 'Create' ? orb(it, kind === 'aura' ? 58 : 52) : tab(it, accent ?? C.violet, dark ? 'rgba(245,246,252,0.62)' : C.inkSoft))}
      </View>
    </View>
  );
}
const s = liveSheet(() => StyleSheet.create({
  wrap: { position: 'absolute', left: 16, right: 16, alignItems: 'center' },
  strip: { position: 'absolute', left: 0, right: 0, bottom: 0, flexDirection: 'row', alignItems: 'flex-end', borderTopWidth: 1, paddingTop: vsp(6) },
  stripCell: { flex: 1, minHeight: 52, alignItems: 'center', justifyContent: 'center', gap: 2 },
  mark: { position: 'absolute', top: -6, width: 28, height: 3 },
  stripLbl: { fontSize: vfs(11), fontWeight: '700' },
  float: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', borderRadius: 34, height: 68, paddingHorizontal: vsp(10), width: '100%', maxWidth: 420, borderWidth: 1, shadowColor: '#070A1A', shadowOpacity: 0.22, shadowRadius: 34, shadowOffset: { width: 0, height: 12 }, elevation: 12 },
  dock: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-around', borderRadius: 28, height: 72, paddingHorizontal: vsp(8), width: '100%', maxWidth: 440, borderWidth: 1, shadowColor: '#1B2A7A', shadowOpacity: 0.14, shadowRadius: 24, shadowOffset: { width: 0, height: 10 }, elevation: 10 },
  side: { position: 'absolute', right: 12 },
  sideBar: { borderRadius: 22, padding: vsp(6), gap: 6, alignItems: 'center', shadowColor: '#10131F', shadowOpacity: 0.12, shadowRadius: 16, shadowOffset: { width: 0, height: 6 }, elevation: 8 },
  tab: { height: 48, minWidth: 48, borderRadius: 24, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6, paddingHorizontal: vsp(12) },
  sq: { width: 48, minWidth: 48, paddingHorizontal: 0, borderRadius: 14 },
  lbl: { color: '#fff', fontWeight: '700', fontSize: vfs(13), maxWidth: 72 },
}));
