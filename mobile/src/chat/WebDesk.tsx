/** Owner 15 Dec "OK all": LoopVib on a computer looks like WhatsApp Web (features.webDesk, OFF).
 *  Wide browser only: a rail of sections on the left, the chat list beside the open chat. Phones never change. */
import React, { useMemo, useState } from 'react';
import { Platform, Text, View, useWindowDimensions } from 'react-native';
import { useConfig, t as $t } from '../lib/config';
import { C, T } from '../theme/tokens';
import { ChatIcon } from './ChatIcon';
import { isDesk, deskNav, type Pane } from '../lib/webDesk';
export { isDesk, deskNav, DESK_MIN } from '../lib/webDesk';

export function useDesk() {
  const on = useConfig(s => (s.cfg.features as any)?.webDesk === true); const { width } = useWindowDimensions();
  return isDesk(Platform.OS, width, on);
}

export function DeskChats({ navigation, List, Room, New }: { navigation: any; List: React.ComponentType<any>; Room: React.ComponentType<any>; New?: React.ComponentType<any> }) {
  const [pane, setPane] = useState<Pane>(null);
  const nav = useMemo(() => deskNav(navigation, setPane), [navigation]);
  const Here = pane?.name === 'NewChat' ? New : pane ? Room : null;
  return (
    <View style={{ flex: 1, flexDirection: 'row', backgroundColor: C.bg }}>
      <View style={{ width: 380, borderRightWidth: 1, borderRightColor: C.line }}><List navigation={nav} /></View>
      <View style={{ flex: 1 }}>
        {pane && Here ? <Here key={pane.name + (pane.params?.id ?? '')} navigation={nav} route={{ key: 'desk-' + pane.name + (pane.params?.id ?? ''), name: pane.name, params: pane.params ?? {} }} /> : (
          <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24 }}>
            <ChatIcon name="lock" size={40} color={C.inkSoft} />
            <Text style={[T.h3, { marginTop: 12 }]}>{$t('app.chat.WebDesk.empty_title', 'LoopVib on your computer')}</Text>
            <Text style={[T.small, { marginTop: 6, textAlign: 'center', maxWidth: 360 }]}>{$t('app.chat.WebDesk.empty_sub', 'Pick a chat on the left. Your messages stay locked end to end.')}</Text>
          </View>)}
      </View>
    </View>
  );
}
