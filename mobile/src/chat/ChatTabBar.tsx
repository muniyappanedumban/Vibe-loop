import { vfs, vsp } from '../theme/tokens';
import { inkOn } from '../lib/contrast';
import { liveSheet } from '../theme/liveSheet';
import { SkylineTabBar } from '../navigation/SkylineTabBar';
import { useSkyline } from '../theme/skylineHooks';
import React from 'react';
import { View, Pressable, Text, StyleSheet } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import type { BottomTabBarProps } from '@react-navigation/bottom-tabs';
import { ChatIcon, ChatIconName } from './ChatIcon';
import { CC } from './theme';
import { useConfig, useStrings } from '../lib/config';
import { useChat } from './useChat';
import { NAV } from '../theme/applyTheme';
import { FloatDock } from '../components/FloatDock';
import { DesignTabBar } from '../navigation/DesignTabBar';
import { barFor } from '../theme/designLook';
import { partOf } from '../theme/designs';
import { hushUnread } from '../lib/counts';
import { useVaultForCounts } from './vault';
// Chat module tab bar: a light "dock" with square duotone icons (Social uses the dark pill bar).
export function ChatTabBar({ state, navigation }: BottomTabBarProps) {
  const ins = useSafeAreaInsets(); const items = useConfig(s => s.cfg.nav.chat); const strings = useStrings();
  const vault = useVaultForCounts(); const chatBadge = useChat(s => hushUnread(s.convs, vault)); const reqs = useChat(s => s.incoming.length);
  const sky = useSkyline('hush');   // R190 Skyline (OFF = null): the same floating bar as Glow in Hush's tokens; same routes, badges and tabPress
  if (sky) return <SkylineTabBar sky={sky} items={state.routes.map((r, i) => { const on = state.index === i; const it = items.find(x => x.key === r.name);
    const name = (({ Chats: 'chats', Friends: 'friends', Vibes: 'vibes', Towns: 'towns', ChatMe: 'me', Inbox: 'chats', Rooms: 'hash', Work: 'board', VaultTab: 'lock', HushMe: 'me' } as Record<string, ChatIconName>)[r.name] ?? 'chats');
    return { key: r.key, name: r.name, icon: 'chat' as any, label: strings[`nav.${r.name}`] ?? it?.label ?? r.name, focused: on, badge: (r.name === 'Chats' || r.name === 'Inbox') ? chatBadge : r.name === 'Friends' ? reqs : 0,
      iconEl: (color: string, size: number) => <ChatIcon name={name} size={size} color={color} />,
      onPress: () => { const e = navigation.emit({ type: 'tabPress', target: r.key, canPreventDefault: true }); if (!on && !e.defaultPrevented) navigation.navigate(r.name); } }; })} />;
  // R110 (vibeloop1): Hush follows the same design key as Glow; no design = today's Hush dock/pill exactly.
  const bar = barFor(partOf('bar'));
  if (bar) return <DesignTabBar kind={bar} accent={CC.teal} pal={{ bg: CC.bg, surface: CC.surface, ink: CC.ink, soft: CC.inkSoft, line: CC.line, main: CC.teal }} items={state.routes.map(r => { const on = state.routes[state.index]?.key === r.key; const it = items.find(x => x.key === r.name);
    const name = (({ Chats: 'chats', Friends: 'friends', Vibes: 'vibes', Towns: 'towns', ChatMe: 'me', Inbox: 'chats', Rooms: 'hash', Work: 'board', VaultTab: 'lock', HushMe: 'me' } as Record<string, ChatIconName>)[r.name] ?? 'chats');
    return { key: r.key, name: r.name, icon: 'chat' as any, label: strings[`nav.${r.name}`] ?? it?.label ?? r.name, focused: on, badge: (r.name === 'Chats' || r.name === 'Inbox') ? chatBadge : r.name === 'Friends' ? reqs : 0,
      iconEl: (color: string, size: number) => <ChatIcon name={name} size={size} color={color} />,
      onPress: () => { const e = navigation.emit({ type: 'tabPress', target: r.key, canPreventDefault: true }); if (!on && !e.defaultPrevented) navigation.navigate(r.name); } }; })} />;
  if (NAV.chat !== 'pill') return (
    <FloatDock primary={CC.teal} ink={CC.ink} muted={CC.inkSoft} canvas={CC.bg} surface={CC.surface} badgeColor={CC.coral} items={state.routes.map((r, i) => {
      const on = state.index === i; const it = items.find(x => x.key === r.name); const label = strings[`nav.${r.name}`] ?? it?.label ?? r.name;
      const badge = (r.name === 'Chats' || r.name === 'Inbox') ? chatBadge : r.name === 'Friends' ? reqs : 0;
      const name = (({ Chats: 'chats', Friends: 'friends', Vibes: 'vibes', Towns: 'towns', ChatMe: 'me', Inbox: 'chats', Rooms: 'hash', Work: 'board', VaultTab: 'lock', HushMe: 'me' } as Record<string, ChatIconName>)[r.name] ?? 'chats');
      return { key: r.key, label, focused: on, badge, onPress: () => { const e = navigation.emit({ type: 'tabPress', target: r.key, canPreventDefault: true }); if (!on && !e.defaultPrevented) navigation.navigate(r.name); },
        icon: (color: string, size: number) => <ChatIcon name={name} size={size} color={color} fill={on ? CC.tealSoft : 'transparent'} /> };
    })} />
  );
  return (
    <View accessibilityRole="tablist" role="tablist" style={NAV.chat === 'pill' ? [s.pill, { bottom: Math.max(ins.bottom, 14) }] : [s.dock, { paddingBottom: Math.max(ins.bottom, 10) }]}>
      {state.routes.map((r, i) => {
        const on = state.index === i; const it = items.find(x => x.key === r.name); const label = strings[`nav.${r.name}`] ?? it?.label ?? r.name;
        const badge = (r.name === 'Chats' || r.name === 'Inbox') ? chatBadge : r.name === 'Friends' ? reqs : 0;
        return (
          <Pressable key={r.key} onPress={() => { const e = navigation.emit({ type: 'tabPress', target: r.key, canPreventDefault: true }); if (!on && !e.defaultPrevented) navigation.navigate(r.name); }} style={s.item} accessibilityRole="tab" accessibilityState={{ selected: on }} aria-selected={on} accessibilityLabel={badge ? `${badge} ${label}, new` : label}>
            <View style={[s.iconWrap, on && { backgroundColor: NAV.chat === 'pill' ? CC.teal : CC.ink }]}><ChatIcon name={(({ Chats: 'chats', Friends: 'friends', Vibes: 'vibes', Towns: 'towns', ChatMe: 'me', Inbox: 'chats', Rooms: 'hash', Work: 'board', VaultTab: 'lock', HushMe: 'me' } as Record<string, ChatIconName>)[r.name] ?? 'chats')} size={22} color={on ? inkOn(NAV.chat === 'pill' ? CC.teal : CC.ink) : NAV.chat === 'pill' ? 'rgba(255,255,255,.7)' : CC.inkSoft} fill={on ? (NAV.chat === 'pill' ? 'rgba(255,255,255,.3)' : CC.teal) : undefined} />
              {badge ? <View style={s.badge}><Text maxFontSizeMultiplier={1.3} style={[s.badgeT, { color: inkOn(CC.coral) }]}>{badge}</Text></View> : null}</View>
            <Text maxFontSizeMultiplier={1.3} numberOfLines={1} style={[s.lbl, NAV.chat === 'pill' && { color: 'rgba(255,255,255,.7)' }, on && { color: NAV.chat === 'pill' ? '#fff' : CC.ink }]}>{badge ? ' ' : ''}{label}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}
const s = liveSheet(() => StyleSheet.create({
  pill: { position: 'absolute', left: 14, right: 14, flexDirection: 'row', backgroundColor: CC.night, borderRadius: 26, paddingVertical: vsp(8), paddingHorizontal: vsp(6), shadowColor: '#000', shadowOpacity: 0.25, shadowRadius: 16, elevation: 10 },
  dock: { position: 'absolute', left: 0, right: 0, bottom: 0, flexDirection: 'row', backgroundColor: 'rgba(255,255,255,0.97)', borderTopWidth: 1, borderTopColor: CC.line, paddingTop: vsp(8), paddingHorizontal: vsp(8) },
  item: { flex: 1, alignItems: 'center', gap: 3 }, iconWrap: { width: 46, height: 34, borderRadius: 12, alignItems: 'center', justifyContent: 'center' },
  lbl: { fontSize: vfs(11), fontWeight: '700', color: CC.inkSoft },
  badge: { position: 'absolute', top: -4, right: 0, minWidth: 20, height: 20, borderRadius: 10, backgroundColor: CC.coral, alignItems: 'center', justifyContent: 'center', paddingHorizontal: vsp(4), borderWidth: 2, borderColor: '#fff' }, badgeT: { color: '#fff', fontSize: Math.max(11, vfs(11)), fontWeight: '700' }      /* 27 Dec design check: never under 11 points (was 9 on small phones) */,
}));
