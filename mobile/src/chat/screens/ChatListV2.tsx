// Modern chat list (owner order, 7 Dec): one clean list of your Hush chats. Shown only while features.appLayoutV2 is ON
// (ChatList wrapper). It reuses the same data (useChat, the Vault view, the chat-list rules) and the same ChatRoom route.
// Folders, requests, the long-press menu and archive stay on the classic list, reached from "Classic view".
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, TextInput, StyleSheet } from 'react-native';
import { useChat, Conv } from '../useChat';
import { useShown } from '../vault';
import { CScreen, CTop, CAvatar } from '../ui';
import { C, R, S, T } from '../../theme/tokens';
import { t as $t, useFeature } from '../../lib/config';
import { call, online } from '../../lib/api';
import { Icon } from '../../components/Icon';
import { flameOf } from '../flameBadge';   // L1567 friend badges (flameBadges, OFF)
import { date, dateTime } from '../../lib/locale';

// India time, as the classic list shows it (lib/locale pins IST): today shows the time, other days the date.
const when = (at?: number) => {
  if (!at) return '';
  const day = (t: number) => date(t, { day: 'numeric', month: 'numeric', year: 'numeric' });
  return day(at) === day(Date.now()) ? dateTime(at, { hour: '2-digit', minute: '2-digit' }) : date(at, { day: 'numeric', month: 'short' });
};


export default function ChatListV2({ navigation, onClassic }: { navigation: any; onClassic: () => void }) {
  const st = useChat(); const shown = useShown();
  const fbOn = useFeature('flameBadges'), csOn = useFeature('addons.hush.chatStreak'); const badgesOn = fbOn && csOn;   // both hooks every render
  const [flames, setFlames] = useState<{ convId: string; current: number }[] | null>(null);
  useEffect(() => { setFlames(null); if (badgesOn && online()) call<any[]>('GET', `/addons/b14/streaks?tz=330&badges=1`).then(setFlames).catch(() => setFlames(null)); }, [badgesOn]);
  const [q, setQ] = useState('');
  const rows = st.convs
    .filter(c => shown(c.id) && !c.archived && !c.request)
    .filter(c => !q.trim() || c.title.toLowerCase().includes(q.trim().toLowerCase()))
    .sort((a, b) => Number(b.pinned) - Number(a.pinned) || (b.last?.at ?? 0) - (a.last?.at ?? 0));
  const open = (c: Conv) => navigation.navigate('ChatRoom', { id: c.id, title: c.title });
  return (
    <CScreen>
      <CTop title={$t('app.chat.screens.ChatListV2.title', 'Chats')} sub={$t('app.chat.screens.ChatListV2.sub', 'Private, end-to-end where your chat allows')} />
      <TextInput value={q} onChangeText={setQ} placeholder={$t('app.chat.screens.ChatListV2.search', 'Search chats')} placeholderTextColor={C.inkSoft} style={st_.search} accessibilityLabel={$t('app.chat.screens.ChatListV2.search', 'Search chats')} />
      {rows.length === 0 ? <Text style={st_.empty}>{$t('app.chat.screens.ChatListV2.empty', 'No chats yet. Start one from New chat.')}</Text> : null}
      {rows.map(c => (
        <Pressable key={c.id} onPress={() => open(c)} accessibilityRole="button" accessibilityLabel={c.title} style={({ pressed }) => [st_.row, pressed && { opacity: 0.85 }]}>
          <CAvatar name={c.title} size={48} online={!c.group && !!c.members[0]?.lastSeen && Date.now() - (c.members[0].lastSeen ?? 0) < 300000} />
          <View style={{ flex: 1, minWidth: 0 }}>
            <View style={st_.line}><Text style={st_.title} numberOfLines={1}>{c.pinned ? '● ' : ''}{c.title}</Text>{flameOf(flames, c.id) ? <View style={st_.flame} accessibilityLabel={`${flameOf(flames, c.id)} ${$t('app.chat.screens.ChatListV2.flame_days', 'day Flame')}`}><Icon name="flame" size={13} color={C.lime} /><Text style={st_.flameT}>{flameOf(flames, c.id)}</Text></View> : null}<Text style={st_.time}>{when(c.last?.at)}</Text></View>
            <Text style={st_.preview} numberOfLines={1}>{c.last?.text ?? $t('app.chat.screens.ChatListV2.no_messages', 'No messages yet')}</Text>
          </View>
          {c.unread > 0 ? <View style={st_.badge}><Text style={st_.badgeT}>{c.unread > 99 ? '99+' : c.unread}</Text></View> : null}
        </Pressable>
      ))}
      <Pressable onPress={onClassic} accessibilityRole="button" style={st_.classic}><Text style={st_.classicT}>{$t('app.chat.screens.ChatListV2.classic', 'Classic view (folders, requests, archive)')}</Text></Pressable>
    </CScreen>
  );
}

const st_ = StyleSheet.create({
  flame: { flexDirection: 'row', alignItems: 'center', gap: 2, marginLeft: S.xs },
  flameT: { ...T.small, color: C.ink, fontWeight: '700' } as any,
  search: { marginHorizontal: S.md, marginTop: S.sm, borderWidth: 1, borderColor: C.line, borderRadius: R.pill, backgroundColor: C.surface, color: C.ink, paddingHorizontal: S.md, paddingVertical: 10, fontSize: 15 },
  row: { flexDirection: 'row', alignItems: 'center', gap: S.md, paddingHorizontal: S.md, paddingVertical: S.md, backgroundColor: C.surface, borderBottomWidth: 1, borderBottomColor: C.line, minHeight: 64 },
  line: { flexDirection: 'row', alignItems: 'center', gap: S.sm },
  title: { ...T.body, color: C.ink, fontWeight: '700', flex: 1 } as any,
  time: { ...T.small, color: C.inkSoft } as any,
  preview: { ...T.small, color: C.inkSoft, marginTop: 2 } as any,
  badge: { minWidth: 22, height: 22, borderRadius: 11, backgroundColor: C.pink, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 6 },
  badgeT: { color: C.white, fontSize: 12, fontWeight: '800' },
  empty: { ...T.body, color: C.inkSoft, textAlign: 'center', marginTop: S.xl } as any,
  classic: { alignItems: 'center', padding: S.md, marginTop: S.md },
  classicT: { color: C.violet, fontWeight: '700' },
});
