// appLayoutV2: the Glow bottom bar (Home / Videos / Create / Messages / Library). Drawn only while features.appLayoutV2 is ON.
// Colours and type come from the theme tokens; each tab opens an existing screen (see glowTabs.ts).
import { vfs, vsp } from '../theme/tokens';
import React from 'react';
import { RajiRailItem } from '../components/RajiRailItem';
import { liveSheet } from '../theme/liveSheet';
import { View, Text, Pressable, StyleSheet } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { GLOW_TABS, glowTabFor } from './glowTabs';
import { pressTab } from './tabPress';
import { SIMPLE_GLOW, simpleTabFor } from '../lib/simpleMode';
import { switchModule } from '../components/ModuleSwitch';
import { useConfig } from '../lib/config';
import { useOwnLook, useOwnWord } from '../lib/own';
import { OWN_GLOW } from '../lib/ownLook';
import { OwnBar, SkylineTabBar } from './SkylineTabBar';
import { useSkyline } from '../theme/skylineHooks';
import { Icon, type IconName } from '../components/Icon';

const SKY_ICON: Record<string, IconName> = { home: 'home', videos: 'play', create: 'plus', messages: 'chat', library: 'user' };

/** LoopVib places (ownNames): Home, Watch, Me and the Make button. Find opens from the search on top. */
export function OwnGlowBar({ state, navigation }: { state: any; navigation: any }) {
  const sky = useSkyline('glow'), word = useOwnWord(), left = useOwnLook().makeLeft === true; const here = state?.routes?.[state?.index]?.name; if (!sky) return null;
  const go = (route: string) => pressTab(state, navigation, route, () => navigation.navigate(route));
  return <OwnBar sky={sky} left={left} make={{ label: word('make', 'Create'), onPress: () => go('Create') }} items={OWN_GLOW.map(p => ({ key: p.id, label: word(p.id, p.plain), focused: p.route === here, onPress: () => go(p.route) }))} />;
}

/** Simple LoopVib: Home, Search, +, Videos, Profile. Drawn by the Skyline bar; with Skyline off, the same five as plain labels. */
export function SimpleGlowBar({ state, navigation, rail }: { state: any; navigation: any; rail?: boolean }) {
  const cur = simpleTabFor(SIMPLE_GLOW, state?.routes?.[state?.index]?.name); const sky = useSkyline('glow');
  const go = (t: typeof SIMPLE_GLOW[number]) => pressTab(state, navigation, t.route, () => navigation.navigate(t.route));
  if (rail) return (   /* owner 15 Dec: Glow on a wide browser, sections in a rail on the left (webDesk) */
    <View style={st.rail} accessibilityRole="tablist">
      {SIMPLE_GLOW.filter(t => state?.routes?.some((r: any) => r.name === t.route)).map(t => { const on = t.key === cur.key; return (
        <Pressable key={t.key} accessibilityRole="tab" accessibilityLabel={t.label} accessibilityState={{ selected: on }} onPress={() => go(t)} style={[st.railItem, on && { backgroundColor: C.violetSoft }]}>
          <Icon name={t.icon as IconName} size={22} color={on ? C.violet : C.inkSoft} />
</Pressable>); })}
      <RajiRailItem navigation={navigation} />
    </View>);
  if (sky) return <SkylineTabBar sky={sky} items={SIMPLE_GLOW.map(t => ({ key: t.key, name: t.route, label: t.label, icon: t.icon as IconName, focused: t.key === cur.key, centre: t.centre === true, onPress: () => go(t) }))} onVideo={cur.key === 'videos'} />;
  return (
    <View style={st.bar} accessibilityRole="tablist">
      {SIMPLE_GLOW.map(t => { const on = t.key === cur.key; return (
        <Pressable key={t.key} accessibilityRole="tab" accessibilityLabel={t.label} accessibilityState={{ selected: on }} onPress={() => go(t)} style={st.item}>
          <Icon name={t.icon as IconName} size={22} color={on ? C.violet : C.inkSoft} />{on ? <View style={{ position: 'absolute', bottom: 3, width: 14, height: 3, borderRadius: 2, backgroundColor: C.violet }} /> : null}</Pressable>); })}
    </View>
  );
}

export function GlowBar({ state, navigation }: { state: any; navigation: any }) {
  const current = glowTabFor(state?.routes?.[state?.index]?.name);
  const sky = useSkyline('glow');
  // Messages is a tab of Hush: the Glow navigator doesn't know it, so navigate() did nothing (13 Dec). Change sides the way the Glow/Hush switch does.
  const hushOn = useConfig(x => x.cfg.modules.chat !== false); const tabs = GLOW_TABS.filter(t => hushOn || t.space !== 'chat');
  const open = (t: typeof GLOW_TABS[number]) => (t.space === 'chat' ? switchModule(navigation, 'chat', { screen: t.route }) : pressTab(state, navigation, t.route, () => navigation.navigate(t.route)));
  // R190 full rebuild: while Skyline is ON the five-tab layout draws the same floating bar as the classic one (icons, raised Create).
  if (sky) return <SkylineTabBar sky={sky} items={tabs.map(t => ({ key: t.key, name: t.route, label: t.label, icon: SKY_ICON[t.key], focused: t.key === current.key, centre: t.key === 'create',
    onPress: () => open(t) }))} onVideo={current.key === 'videos'} />;
  return (
    <View style={st.bar} accessibilityRole="tablist">
      {tabs.map(t => {
        const on = t.key === current.key;
        return (
          <Pressable key={t.key} accessibilityRole="tab" accessibilityLabel={t.label} accessibilityState={{ selected: on }}
            onPress={() => open(t)} style={st.item}>
            <Icon name={SKY_ICON[t.key]} size={22} color={on ? C.violet : C.inkSoft} />{on ? <View style={{ position: 'absolute', bottom: 3, width: 14, height: 3, borderRadius: 2, backgroundColor: C.violet }} /> : null}
          </Pressable>
        );
      })}
    </View>
  );
}

const st = liveSheet(() => StyleSheet.create({
  rail: { width: 92, backgroundColor: C.surface, borderRightWidth: 1, borderRightColor: C.line, paddingTop: vsp(16), gap: 6, alignItems: 'center' },
  railItem: { width: 84, minHeight: 56, borderRadius: 14, alignItems: 'center', justifyContent: 'center', gap: 2 },
  railLabel: { fontSize: vfs(11), fontWeight: '700' },
  bar: { flexDirection: 'row', backgroundColor: C.surface, borderTopWidth: 1, borderTopColor: C.line, paddingVertical: S.sm, paddingBottom: S.md },
  item: { flex: 1, alignItems: 'center', justifyContent: 'center', minHeight: 44 },
  label: { ...T.small },
}));
