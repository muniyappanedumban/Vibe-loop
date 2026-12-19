import { vfs, vsp } from '../theme/tokens';
import { Ev } from '../lib/motionEvent';
import { DesignTabBar, barFor } from './DesignTabBar';
import { liveSheet } from '../theme/liveSheet';
import { SkylineTabBar } from './SkylineTabBar';
import { useSkyline } from '../theme/skylineHooks';
import { MarkOr } from '../components/Mark';
import { NAV_MARK } from '../lib/vibemarks';
import { partOf } from '../theme/designs';
import { t as $t } from '../lib/config';
import React from 'react';
import { View, Pressable, Text, StyleSheet, useWindowDimensions } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import type { BottomTabBarProps } from '@react-navigation/bottom-tabs';
import { Icon, IconName } from '../components/Icon';
import { C, PRISM, VIVID } from '../theme/tokens';
import { useConfig, useStrings } from '../lib/config';
import { NAV } from '../theme/applyTheme';
import { FloatDock } from '../components/FloatDock';
import { arrange, tabEditorOn } from '../lib/tabOrder';
import { useTabPrefs } from '../lib/tabPrefs';

const ICONS: Record<string, { icon: IconName; label: string }> = {
  Home: { icon: 'home', label: 'Hub' }, Explore: { icon: 'compass', label: 'Drift' }, Create: { icon: 'plus', label: 'Make' },
  Motion: { icon: 'motion', label: 'Flicks' }, Profile: { icon: 'user', label: 'Me' },
  Today: { icon: 'home', label: 'Today' }, Spaces: { icon: 'users', label: 'Nooks' }, Me: { icon: 'user', label: 'Me' },  // V2 §0.2 (features.navV2)
};

export function TabBar({ state, navigation }: BottomTabBarProps) {
  const [make, setMake] = React.useState(0); const ins = useSafeAreaInsets(); const { width } = useWindowDimensions(); const compact = width < 380; const strings = useStrings(); const cfgNav = useConfig(s => s.cfg.nav.social);
  const editOn = useConfig(s => tabEditorOn(s.cfg.features as any)); const prefs = useTabPrefs(); const shown = arrange(state.routes.map(r => r.name), prefs, editOn);   // audit 5C tab editor (OFF)
  const routes = shown.map(n => state.routes.find(r => r.name === n)!).filter(Boolean);
  const sky = useSkyline('glow');   // R190 Skyline (OFF = null): the owner's pick of bar, same routes and tabPress
  if (sky) return <SkylineTabBar sky={sky} items={routes.map(r => { const focused = state.routes[state.index]?.key === r.key; const base = ICONS[r.name] ?? { icon: 'home' as IconName, label: r.name };
    return { key: r.key, name: r.name, icon: base.icon, focused, centre: r.name === 'Create', label: strings[`nav.${r.name}`] ?? cfgNav.find(x => x.key === r.name)?.label ?? base.label,
      onPress: () => { const e = navigation.emit({ type: 'tabPress', target: r.key, canPreventDefault: true }); if (!focused && !e.defaultPrevented) navigation.navigate(r.name); } }; })} />;
  const bar = barFor(partOf('bar'));   // R110: Stage, Tiles and Aura draw their own bar; today's look and the other designs keep this one
  if (bar) return <DesignTabBar kind={bar} items={routes.map(r => { const focused = state.routes[state.index]?.key === r.key; const base = ICONS[r.name] ?? { icon: 'home' as IconName, label: r.name };
    return { key: r.key, name: r.name, icon: base.icon, focused, label: strings[`nav.${r.name}`] ?? cfgNav.find(x => x.key === r.name)?.label ?? base.label,
      onPress: () => { const e = navigation.emit({ type: 'tabPress', target: r.key, canPreventDefault: true }); if (!focused && !e.defaultPrevented) navigation.navigate(r.name); } }; })} />;
  if (NAV.social === 'dock') return (
    <FloatDock primary={C.lime} ink={C.ink} muted={C.inkSoft} canvas={C.bg} surface={C.surface} items={routes.map(r => {
      const focused = state.routes[state.index]?.key === r.key; const base = ICONS[r.name] ?? { icon: 'home' as IconName, label: r.name };
      const label = strings[`nav.${r.name}`] ?? cfgNav.find(x => x.key === r.name)?.label ?? base.label;
      const go = () => { const e = navigation.emit({ type: 'tabPress', target: r.key, canPreventDefault: true }); if (!focused && !e.defaultPrevented) navigation.navigate(r.name); };
      return { key: r.key, label, focused, onPress: go, icon: (color: string, size: number) => r.name === 'Create' && !focused
        ? <LinearGradient colors={VIVID as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ width: size + 12, height: size + 12, borderRadius: 12, alignItems: 'center', justifyContent: 'center' }}><Icon name="plus" size={size - 4} color="#fff" stroke={2.4} duo={false} /></LinearGradient>
        : <MarkOr id={NAV_MARK[r.name] ?? 'VL_NAV_MORE'} size={size} state={focused ? 'active' : undefined}><Icon name={base.icon} size={size} color={color} duo={false} stroke={focused ? 2.2 : 1.9} /></MarkOr> };
    })} />
  );
  return (
    <View pointerEvents="box-none" style={[s.wrap, compact && s.wrapC, { bottom: Math.max(ins.bottom, 14) }]}>
      <View style={s.bar} accessibilityRole="tablist" role="tablist">
        {routes.map(r => {
          const focused = state.routes[state.index]?.key === r.key; const base = ICONS[r.name] ?? { icon: 'home' as IconName, label: r.name }; const m = { icon: base.icon, label: strings[`nav.${r.name}`] ?? cfgNav.find(x => x.key === r.name)?.label ?? base.label };
          const go = () => { if (r.name === 'Create') setMake(n => n + 1); const e = navigation.emit({ type: 'tabPress', target: r.key, canPreventDefault: true }); if (!focused && !e.defaultPrevented) navigation.navigate(r.name); };
          if (r.name === 'Create') return (
            <Pressable key={r.key} onPress={go} accessibilityRole="button" accessibilityLabel={$t("app.navigation.TabBar.create", "Create")} style={[s.orbWrap, compact && s.orbWrapC]}>
              <Ev motionKey="glow.make_button" kind="pop" when={make > 0} trigger={make}><LinearGradient colors={PRISM as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={[s.orb, compact && s.orbC]}><Icon name="plus" size={26} color="#fff" stroke={2.6} /></LinearGradient></Ev>
            </Pressable>
          );
          return (
            <Pressable key={r.key} onPress={go} accessibilityRole="tab" accessibilityState={{ selected: focused }} aria-selected={focused} accessibilityLabel={m.label} style={[s.item, compact && s.itemC, focused && s.itemOn, focused && compact && s.itemOnC]}>
              <MarkOr id={NAV_MARK[r.name] ?? 'VL_NAV_MORE'} size={21} state={focused ? 'active' : undefined}><Icon name={m.icon} size={21} color={focused ? C.ink : 'rgba(255,255,255,0.62)'} /></MarkOr>
              {focused ? <Text maxFontSizeMultiplier={1.3} style={[s.lbl, compact && s.lblC]} numberOfLines={1}>{m.label}</Text> : null}
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}
const s = liveSheet(() => StyleSheet.create({
  dock: { position: 'absolute', left: 0, right: 0, bottom: 0, flexDirection: 'row', alignItems: 'center', backgroundColor: C.surface, borderTopWidth: 1, borderTopColor: C.line, paddingTop: vsp(8) },
  dockItem: { flex: 1, alignItems: 'center', gap: 3 }, dockLbl: { fontSize: vfs(11), fontWeight: '700', color: C.inkSoft }, dockDot: { width: 5, height: 5, borderRadius: 3, backgroundColor: C.violet },
  dockOrb: { width: 50, height: 40, borderRadius: 14, alignItems: 'center', justifyContent: 'center' },
  wrap: { position: 'absolute', left: 16, right: 16, alignItems: 'center' },
  bar: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', backgroundColor: C.night, borderRadius: 999, padding: vsp(7), width: '100%', maxWidth: 420, shadowColor: '#0E1838', shadowOpacity: 0.3, shadowRadius: 20, shadowOffset: { width: 0, height: 10 }, elevation: 12 },
  item: { height: 50, minWidth: 50, borderRadius: 25, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6, paddingHorizontal: vsp(12) },
  itemOn: { backgroundColor: C.lime, paddingHorizontal: vsp(16) },
  lbl: { color: C.ink, fontWeight: '700', fontSize: vfs(13), maxWidth: 72 },
  // Small phones (< 380dp wide, e.g. 320–360dp Androids): tighter pills so all five tabs fit inside the bar.
  wrapC: { left: 10, right: 10 }, itemC: { minWidth: 44, height: 46, paddingHorizontal: vsp(10), gap: 5 }, itemOnC: { paddingHorizontal: vsp(12) },
  lblC: { fontSize: vfs(12), maxWidth: 56 }, orbWrapC: { marginTop: -22 }, orbC: { width: 56, height: 56, borderRadius: 28, borderWidth: 4 },
  orbWrap: { marginTop: -26 },
  orb: { width: 62, height: 62, borderRadius: 31, alignItems: 'center', justifyContent: 'center', borderWidth: 5, borderColor: C.bg },
}));
