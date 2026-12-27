/** Owner 15 Dec "OK all": LoopVib on a computer looks like a desktop chat app (features.webDesk, OFF).
 *  Wide browser only: a rail of sections on the left, the chat list beside the open chat. Phones never change. */
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useMemo, useState } from 'react';
import { Platform, Pressable, Text, View, useWindowDimensions } from 'react-native';
import { useConfig, t as $t } from '../lib/config';
import { RajiRailItem } from '../components/RajiRailItem';
import { C, T } from '../theme/tokens';
import { ChatIcon } from './ChatIcon';
import { GroundRoom, SkyGlassGround } from '../components/SkyGlassGround';
import { useSkyline } from '../theme/skylineHooks';
import { CC } from './theme';
import { isDesk, deskNav, type Pane } from '../lib/webDesk';
export { isDesk, deskNav, DESK_MIN } from '../lib/webDesk';

export function useDesk() {
  const on = useConfig(s => (s.cfg.features as any)?.webDesk === true); const { width } = useWindowDimensions();
  return isDesk(Platform.OS, width, on);
}

export function DeskChats({ navigation, List, Room, New, first, onPane }: { /** what stands on the right now: the list opens it as a page when the window gets narrow */ onPane?: (p: Pane) => void; /** a chat opened straight from a link or a notification */ first?: any; navigation: any; List: React.ComponentType<any>; Room: React.ComponentType<any>; New?: React.ComponentType<any> }) {
  const [pane, setPane] = useState<Pane>(first?.id ? { name: 'ChatRoom', params: first } as Pane : null);
  useEffect(() => { onPane?.(pane); }, [pane]);
  const nav = useMemo(() => deskNav(navigation, x => (x || !first ? setPane(x) : navigation.canGoBack() ? navigation.goBack() : navigation.navigate('ChatMain'))), [navigation]);
  const sky = useSkyline('hush'); const glass = sky?.glass ? sky : null;   // the empty side has Hush's ground, like the list beside it
  const Here = pane?.name === 'NewChat' ? New : pane ? Room : null;
  return (
    <View style={{ flex: 1, flexDirection: 'row', backgroundColor: C.bg }}>
      <View style={{ width: 380, borderRightWidth: 1, borderRightColor: C.line }}><List navigation={nav} /></View>
      <View style={{ flex: 1 }}>
        {pane && Here ? <Here key={pane.name + (pane.params?.id ?? '')} navigation={nav} route={{ key: 'desk-' + pane.name + (pane.params?.id ?? ''), name: pane.name, params: pane.params ?? {} }} /> : (
          <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', padding: vsp(24), backgroundColor: glass ? glass.c.bg : CC.bg }}>
            {glass ? <SkyGlassGround glass={glass.glass!} base={glass.c.bg} /> : null}
            <View>{/* its own layer: the glass glow would cover a bare icon */}<ChatIcon name="lock" size={40} color={C.inkSoft} /></View>
            <Text style={[T.h3, { marginTop: 12 }]}>{$t('app.chat.WebDesk.empty_title', 'LoopVib on your computer')}</Text>
            <Text style={[T.small, { marginTop: 6, textAlign: 'center', maxWidth: 360 }]}>{$t('app.chat.WebDesk.empty_sub', 'Pick a chat on the left. Each chat shows how it is protected.')}</Text>
          </View>)}
      </View>
    </View>
  );
}

/** Pages opened on top (Settings, Security, a profile…) on a wide browser: the left rail stays, the page sits in a centred column (webDesk, OFF). */
export const DESK_HOME = new Set(['Main', 'ChatMain', 'SignIn', 'Onboarding', 'AccountRecovery']);
const RAIL = 92, COLUMN = 760;
export function DeskPage({ navigation, wide, children }: { /** a chat: the list and the chat need the whole width */ wide?: boolean; navigation: any; children: React.ReactNode }) {
  const go = (to: string) => navigation.navigate(to); const { width } = useWindowDimensions();
  const room = wide ? 0 : Math.max(0, Math.ceil((width - RAIL - COLUMN) / 2));   // the empty space beside the column
  const items: [string, any, () => void][] = [
    [$t('app.chat.WebDesk.back', 'Back'), 'back', () => (navigation.canGoBack() ? navigation.goBack() : go('Main'))],
    [$t('app.chat.WebDesk.glow', 'Glow'), 'vibes', () => go('Main')],
    [$t('app.chat.WebDesk.hush', 'Hush'), 'chats', () => go('ChatMain')],
  ];
  return (
    <View style={{ flex: 1, flexDirection: 'row', backgroundColor: C.bg }}>
      <View style={{ width: RAIL, paddingTop: vsp(16), gap: 8, alignItems: 'center', borderRightWidth: 1, borderRightColor: C.line }} accessibilityRole="tablist">
        {items.map(([label, icon, on]) => (
          <Pressable key={icon} onPress={on} accessibilityRole="button" accessibilityLabel={label} style={{ width: 84, paddingVertical: vsp(8), borderRadius: 12, alignItems: 'center', gap: 4 }}>
            <ChatIcon name={icon} size={22} color={C.inkSoft} />
            <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={[T.small, { fontSize: vfs(11) }]}>{label}</Text>
          </Pressable>))}
        <RajiRailItem navigation={navigation} />
      </View>
      <View style={{ flex: 1, alignItems: 'center', overflow: 'hidden' }}><View style={{ flex: 1, width: '100%', maxWidth: wide ? undefined : COLUMN }}><GroundRoom.Provider value={room}>{children}</GroundRoom.Provider></View></View>
    </View>
  );
}
