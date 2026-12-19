// appLayoutV2 (owner order, 8 Dec): the Hush bottom bar with five tabs, Chats / Updates / Calls / Communities / You.
// Shown only while features.appLayoutV2 is ON (default OFF); with it OFF the existing ChatTabBar is drawn, as before.
// Each tab opens an existing screen (see hushTabs.ts). Colours and type come from the theme tokens.
import { vfs } from '../theme/tokens';
import React from 'react';
import { RajiRailItem } from '../components/RajiRailItem';
import { liveSheet } from '../theme/liveSheet';
import { View, Text, Pressable, StyleSheet } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { HUSH_TABS as ALL_HUSH_TABS, type HushTab } from './hushTabs';
import { SIMPLE_HUSH } from '../lib/simpleMode';
const SIMPLE_HUSH_TABS = SIMPLE_HUSH.map(t => ({ key: t.key, label: t.label, route: t.route })) as HushTab[];
import { pressTab } from '../navigation/tabPress';
import { tabAlias } from '../lib/tabs';
import { useOwnLook, useOwnWord } from '../lib/own';
import { OWN_HUSH, placeFor } from '../lib/ownLook';
import { TourSpot } from '../components/Tour';
import { OwnBar, SkylineTabBar } from '../navigation/SkylineTabBar';
import { useSkyline } from '../theme/skylineHooks';
import { ChatIcon, ChatIconName } from './ChatIcon';
import { useInboxUnread } from './useInboxUnread';
import { useStrings } from '../lib/config';

// R190 Skyline: the five tabs keep their routes; each gets a Hush icon in the floating bar.
const ICON: Record<string, ChatIconName> = { chats: 'chats', updates: 'bell', calls: 'phone', communities: 'towns', you: 'me' };

// The tabs that are screens of the Hush tab navigator. The others are app screens: navigate to them from the root.
const TAB_SCREENS = new Set(['Chats', 'Towns', 'ChatMe', 'Vibes']);
const SIMPLE_TAB_SCREENS = new Set(['Chats', 'Vibes', 'CallLog', 'ChatMe']);   // in Simple all four are tabs, so the bar stays

/** LoopVib places (ownNames): Talks, Moods, Calls and the New button. "Me" stays the picture on top. */
export function OwnHushBar({ state, navigation }: { state: any; navigation: any }) {
  const sky = useSkyline('hush'), word = useOwnWord(), left = useOwnLook().makeLeft === true, unread = useInboxUnread('hush'); const str = useStrings(); if (!sky) return null;
  const at = (r: string) => (state?.routes?.some((x: any) => x.name === r) ? r : tabAlias(r)); const now = placeFor(OWN_HUSH, state?.routes?.[state?.index]?.name, at);
  return <OwnBar sky={sky} left={left} make={{ label: str['app.components.OwnLook.new'] ?? 'New', onPress: () => navigation.navigate('NewChat') }}
    items={OWN_HUSH.map(p => ({ key: p.id, label: word(p.id, p.plain), focused: p.id === now?.id, badge: p.id === 'talks' ? unread : 0, onPress: () => pressTab(state, navigation, at(p.route), () => navigation.navigate(at(p.route))) }))} />;
}

export function HushTabBar({ state, navigation, simple, rail }: { state: any; navigation: any; simple?: boolean; rail?: boolean }) {
  const HUSH_TABS = simple ? SIMPLE_HUSH_TABS : ALL_HUSH_TABS;   /* Simple LoopVib: Chats, Updates, Calls, Me */
  // With features.navV2 the same screens have other names (Chats = Inbox, Towns = Rooms, ChatMe = HushMe): press and light the one that exists here.
  const has = (r: string) => !!state?.routes?.some((x: any) => x.name === r); const at = (r: string) => (has(r) ? r : tabAlias(r));
  const here = state?.routes?.[state?.index]?.name; const current = HUSH_TABS.find(t => at(t.route) === here) ?? HUSH_TABS.find(t => tabAlias(t.route) === here) ?? HUSH_TABS[0];   // Simple keeps both names (ChatMe and HushMe): light Me for either
  const sky = useSkyline('hush'); const strings = useStrings();
  const unread = useInboxUnread('hush');
  const go = (t: HushTab) => pressTab(state, navigation, at(t.route), () => ((simple ? SIMPLE_TAB_SCREENS : TAB_SCREENS).has(t.route) ? navigation : (navigation.getParent?.() ?? navigation)).navigate(at(t.route)));
  if (rail) return (   /* owner 15 Dec: on a wide browser the sections sit in a rail on the left, like a desktop chat app (webDesk) */
    <View style={st.rail} accessibilityRole="tablist">
      {HUSH_TABS.map(t => { const on = t.key === current.key; return (
        <Pressable key={t.key} accessibilityRole="tab" accessibilityLabel={t.label} accessibilityState={{ selected: on }} onPress={() => go(t)} style={[st.railItem, on && { backgroundColor: C.violetSoft }]}>
          <ChatIcon name={simple && t.key === 'updates' ? 'vibes' : ICON[t.key]} size={22} color={on ? C.violet : C.inkSoft} />
          <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={[st.railLabel, { color: on ? C.violet : C.inkSoft }]}>{simple ? (strings[`nav.simple.${t.key}`] ?? t.label) : t.label}</Text>
          {t.key === 'chats' && unread ? <View style={st.dot} /> : null}
        </Pressable>); })}
      <RajiRailItem navigation={navigation} />
    </View>);
  // owner 19 Dec: Hush's nav is the icon-only OwnBar with Hush's own icons; New chat is the round button.
  if (sky) return <OwnBar sky={sky} make={{ label: strings['app.components.OwnLook.new'] ?? 'New', onPress: () => navigation.navigate('NewChat') }}
    items={HUSH_TABS.map(t => ({ key: t.key, focused: t.key === current.key, badge: t.key === 'chats' ? unread : 0, onPress: () => go(t),
      label: simple ? (strings[`nav.simple.${t.key}`] ?? t.label) : t.label,
      iconEl: (color: string, size: number) => { const ic = <ChatIcon name={simple && t.key === 'updates' ? 'vibes' : ICON[t.key]} size={size} color={color} />; return t.key === 'calls' ? <TourSpot id="hush.call">{ic}</TourSpot> : ic; } }))} />;
  if (sky) return <SkylineTabBar sky={sky} items={HUSH_TABS.map(t => ({ key: t.key, name: t.route, icon: 'chat' as any, label: simple ? (strings[`nav.simple.${t.key}`] ?? t.label) : (strings[`nav.hush.${t.key}`] ?? t.label), focused: t.key === current.key,
    badge: t.key === 'chats' ? unread : 0, iconEl: (color: string, size: number) => { const ic = <ChatIcon name={simple && t.key === 'updates' ? 'vibes' : ICON[t.key]} size={size} color={color} />; return t.key === 'calls' ? <TourSpot id="hush.call">{ic}</TourSpot> : ic; }, onPress: () => go(t) }))} />;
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
  rail: { width: 92, backgroundColor: C.surface, borderRightWidth: 1, borderRightColor: C.line, paddingTop: S.md, gap: 6, alignItems: 'center' },
  railItem: { width: 84, minHeight: 56, borderRadius: 14, alignItems: 'center', justifyContent: 'center', gap: 2 },
  railLabel: { fontSize: vfs(11), fontWeight: '700' },
  dot: { position: 'absolute', top: 8, right: 14, width: 8, height: 8, borderRadius: 4, backgroundColor: C.violet },
}));
