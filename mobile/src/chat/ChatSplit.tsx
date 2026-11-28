// Tablet / TV / desktop: chat list and the open chat side by side (layout twoPane, vlq #353 + vibeloop2 TV/tablet pass).
// The list keeps its own code; we only intercept navigate('ChatRoom', {id}) to fill the right pane. Everything else
// (new chat, search, settings) navigates normally. Phones never see this: the tab uses ChatList directly.
import React, { useMemo, useState } from 'react';
import { View, Text } from 'react-native';
import { ChatList, ChatRoom } from './screens/Chats';
import { CC } from './theme';
import { useLayout } from '../lib/formFactor';

export function ChatListOrSplit(props: any) {
  const lay = useLayout();
  return lay.twoPane ? <ChatSplit {...props} /> : <ChatList {...props} />;
}

function ChatSplit({ navigation, route }: any) {
  const [open, setOpen] = useState<string | null>(null);
  const listNav = useMemo(() => new Proxy(navigation, {
    get: (t, k) => k === 'navigate' ? (name: any, params?: any) => (name === 'ChatRoom' && params?.id ? setOpen(params.id) : t.navigate(name, params)) : (t as any)[k],
  }), [navigation]);
  const roomNav = useMemo(() => new Proxy(navigation, {
    get: (t, k) => k === 'goBack' ? () => setOpen(null) : k === 'canGoBack' ? () => true : (t as any)[k],
  }), [navigation]);
  return <View style={{ flex: 1, flexDirection: 'row', backgroundColor: CC.bg }}>
    <View style={{ width: 380, maxWidth: '40%', borderRightWidth: 1, borderRightColor: CC.line }}><ChatList navigation={listNav} route={route} /></View>
    <View style={{ flex: 1 }}>
      {open ? <ChatRoom key={open} navigation={roomNav} route={{ ...route, name: 'ChatRoom', params: { id: open } }} />
        : <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}><Text style={{ color: CC.inkSoft }}>Pick a chat to open it here</Text></View>}
    </View>
  </View>;
}
