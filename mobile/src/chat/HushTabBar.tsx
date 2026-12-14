// appLayoutV2 (owner order, 8 Dec): the Hush bottom bar with five tabs, Chats / Updates / Calls / Communities / You.
// Shown only while features.appLayoutV2 is ON (default OFF); with it OFF the existing ChatTabBar is drawn, as before.
// Each tab opens an existing screen (see hushTabs.ts). Colours and type come from the theme tokens.
import React from 'react';
import { liveSheet } from '../theme/liveSheet';
import { View, Text, Pressable, StyleSheet } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { HUSH_TABS as ALL_HUSH_TABS, type HushTab } from './hushTabs';
import { SIMPLE_HUSH } from '../lib/simpleMode';
const SIMPLE_HUSH_TABS = SIMPLE_HUSH.map(t => ({ key: t.key, label: t.label, route: t.route })) as HushTab[];
import { pressTab } from '../navigation/tabPress';
import { tabAlias } from '../lib/tabs';
import { SkylineTabBar } from '../navigation/SkylineTabBar';
import { useSkyline } from '../theme/skylineHooks';
import { ChatIcon, ChatIconName } from './ChatIcon';
import { useInboxUnread } from './useInboxUnread';
import { useStrings } from '../lib/config';

// R190 Skyline: the five tabs keep their routes; each gets a Hush icon in the floating bar.
const ICON: Record<string, ChatIconName> = { chats: 'chats', updates: 'bell', calls: 'phone', communities: 'towns', you: 'me' };

// The tabs that are screens of the Hush tab navigator. The others are app screens: navigate to them from the root.
const TAB_SCREENS = new Set(['Chats', 'Towns', 'ChatMe', 'Vibes']);
const SIMPLE_TAB_SCREENS = new Set(['Chats', 'Vibes', 'CallLog', 'ChatMe']);   // in Simple all four are tabs, so the bar stays

export function HushTabBar({ state, navigation, simple }: { state: any; navigation: any; simple?: boolean }) {
  const HUSH_TABS = simple ? SIMPLE_HUSH_TABS : ALL_HUSH_TABS;   /* Simple LoopVib: Chats, Updates, Calls, Me */
  // With features.navV2 the same screens have other names (Chats = Inbox, Towns = Rooms, ChatMe = HushMe): press and light the one that exists here.
  const has = (r: string) => !!state?.routes?.some((x: any) => x.name === r); const at = (r: string) => (has(r) ? r : tabAlias(r));
  const here = state?.routes?.[state?.index]?.name; const current = HUSH_TABS.find(t => at(t.route) === here) ?? HUSH_TABS.find(t => tabAlias(t.route) === here) ?? HUSH_TABS[0];   // Simple keeps both names (ChatMe and HushMe): light Me for either
  const sky = useSkyline('hush'); const strings = useStrings();
  const unread = useInboxUnread('hush');
  const go = (t: HushTab) => pressTab(state, navigation, at(t.route), () => ((simple ? SIMPLE_TAB_SCREENS : TAB_SCREENS).has(t.route) ? navigation : (navigation.getParent?.() ?? navigation)).navigate(at(t.route)));
  if (sky) return <SkylineTabBar sky={sky} items={HUSH_TABS.map(t => ({ key: t.key, name: t.route, icon: 'chat' as any, label: simple ? (strings[`nav.simple.${t.key}`] ?? t.label) : (strings[`nav.hush.${t.key}`] ?? t.label), focused: t.key === current.key,
    badge: t.key === 'chats' ? unread : 0, iconEl: (color: string, size: number) => <ChatIcon name={simple && t.key === 'updates' ? 'vibes' : ICON[t.key]} size={size} color={color} />, onPress: () => go(t) }))} />;
  return (
    <View style={st.bar} accessibilityRole="tablist">
      {HUSH_TABS.map(t => {
        const on = t.key === current.key;
        return (
          <Pressable key={t.key} accessibilityRole="tab" accessibilityLabel={t.label} accessibilityState={{ selected: on }}
            onPress={() => go(t)}
            style={st.item}>
            <Text style={[st.label, { color: on ? C.violet : C.inkSoft, fontWeight: on ? '800' : '600' }]}>{t.label}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const st = liveSheet(() => StyleSheet.create({
  bar: { flexDirection: 'row', backgroundColor: C.surface, borderTopWidth: 1, borderTopColor: C.line, paddingVertical: S.sm, paddingBottom: S.md },
  item: { flex: 1, alignItems: 'center', justifyContent: 'center', minHeight: 44 },
  label: { ...T.small },
}));
