import { vfs, vsp } from '../../theme/tokens';
import { lastLine } from '../lastLine';
import { CANT_OPEN } from '../../lib/encryptionWords';
import { useConfig } from '../../lib/config';
import { liveSheet } from '../../theme/liveSheet';
// Modern chat list (owner order, 7 Dec): one clean list of your Hush chats. Shown only while features.appLayoutV2 is ON
// (ChatList wrapper). It reuses the same data (useChat, the Vault view, the chat-list rules) and the same ChatRoom route.
// Folders, requests, the long-press menu and archive stay on the classic list, reached from "Classic view".
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, TextInput, StyleSheet } from 'react-native';
import { useChatParts, useNewest, chat, Conv, type Msg } from '../useChat';
import { usePart } from '../PartEnd';
import { isHideFx } from '../../lib/moodSet';
import { useSendFxOn } from '../../lib/moodGates';
import { LoadState } from '../../components/UI';
import { useShown } from '../vault';
import { CScreen, CTop, CAvatar, CCard, CInput, CBtn, when as shortWhen } from '../ui';
import { LoopPrint } from '../../engines/LoopPrint';
import { LOOP_ROW } from '../loopRoom';
import { loopWorn } from '../../theme/skyline';
import { useSkyline } from '../../theme/skylineHooks';
import { C, R, S, T } from '../../theme/tokens';
import { t as $t, useFeature } from '../../lib/config';
import { call, online } from '../../lib/api';
import { Icon } from '../../components/Icon';
import { Ev } from '../../lib/motionEvent';
import { flameOf } from '../flameBadge';   // L1567 friend badges (flameBadges, OFF)

const when = (at?: number) => (at ? shortWhen(at) : '');   // today the time, other days the date, as in the chat itself
// a shared post, a photo or a locked message arrives without words: say so, never an empty line
// the words of a locked chat, or sent to stay hidden until opened, are not for the list: the classic list never showed them
const preview = (c: Conv, here?: Msg, fx = false) => (c.locked ? $t('app.screens.PrivateChats.locked_chat', 'Locked chat') : fx && c.last && isHideFx(c.last.effect) && c.last.from !== 'me' ? $t('app.chat.MoodText.hidden_message', 'Hidden message') : c.last ? lastLine(c.last, here, $t, CANT_OPEN) : $t('app.chat.screens.ChatListV2.no_messages', 'No messages yet'));


/** The same face as in the room and the other lists: the person's own picture and colour; a group's own pattern with the new look. */
function Face({ c, size }: { c: Conv; size: number }) {
  if (c.group && loopWorn()) return <View style={{ width: size, height: size, borderRadius: LOOP_ROW.group, overflow: 'hidden' }}><LoopPrint who={c.id} cols={3} rows={3} /></View>;
  const o = c.group ? undefined : c.members[0]; return <CAvatar name={c.title} size={size} {...(o ? { h: o.hue, uri: o.avatar } : {})} online={!!o?.lastSeen && Date.now() - o.lastSeen < 300000} />;
}

export default function ChatListV2({ navigation, onClassic }: { navigation: any; onClassic: () => void }) {
  const st = useChatParts('convs', 'error'); const read = usePart('convs'); const shown = useShown(); const newest = useNewest(); const [drawn, setDrawn] = useState(30);      // a long list is drawn as you scroll
  const fbOn = useFeature('flameBadges'), csOn = useConfig(c => (c.cfg as any).addons?.hush?.chatStreak !== false); const badgesOn = fbOn && csOn;   // both hooks every render
  const [flames, setFlames] = useState<{ convId: string; current: number }[] | null>(null);
  useEffect(() => { setFlames(null); if (badgesOn && online()) call<any[]>('GET', `/addons/b14/streaks?tz=330&badges=1`).then(setFlames).catch(() => setFlames(null)); }, [badgesOn]);
  const [q, setQ] = useState(''); const fx = useSendFxOn('hush');
  const rows = st.convs
    .filter(c => shown(c.id) && !c.archived && !c.request)
    .filter(c => !q.trim() || c.title.toLowerCase().includes(q.trim().toLowerCase()))
    .sort((a, b) => Number(b.pinned) - Number(a.pinned) || (b.last?.at ?? 0) - (a.last?.at ?? 0));
  const said = (c: Conv) => [c.title, c.unread > 0 && `${$t('app.chat.screens.Chats.smart_unread', 'Unread')} ${c.unread}`, preview(c, newest[c.id], fx), when(c.last?.at)].filter(Boolean).join(', ');      // read out: before, only the name was
  const open = (c: Conv) => navigation.navigate('ChatRoom', { id: c.id, title: c.title });
  const sky = useSkyline('hush');
  // R190 full rebuild: the preview's list. Search is the kit's soft pill field; all chats sit in one rounded card with hairlines;
  // the pinned mark and unread count take the accent; "Classic view" is a quiet link.
  if (sky) return (
    <CScreen onNearEnd={() => setDrawn(n => (n < rows.length ? n + 30 : n))}>
      <CTop title={$t('app.chat.screens.ChatListV2.title', 'Chats')} sub={$t('app.chat.screens.ChatListV2.sub', 'Private, end-to-end where your chat allows')} />
      <CInput value={q} onChangeText={setQ} placeholder={$t('app.chat.screens.ChatListV2.search', 'Search chats')} style={{ borderRadius: sky.radius.pill }} />
      {rows.length && !q ? <CBtn small style={{ marginVertical: sky.space.md }} icon="plus" title={$t('app.chat.screens.ChatListV2.new_chat', 'New chat')} onPress={() => navigation.navigate('NewChat')} /> : null /* it was only there while the list was empty (APK 219) */}
      {rows.length === 0 && !q && read.wait ? <LoadState loading /> : rows.length === 0 ? <View style={{ alignItems: 'center', gap: sky.space.md, marginTop: sky.space.xl }}><Text style={[sky.type.body, { color: sky.c.inkSoft, textAlign: 'center', fontFamily: sky.font.body }]}>{q ? $t('app.chat.screens.ChatListV2.none_found', 'No chats match your search.') : st.error || $t('app.chat.screens.ChatListV2.empty2', 'No chats yet.')}</Text>
        {q ? null : st.error ? <CBtn small kind="ink" title={$t('app.chat.screens.ChatListV2.retry', 'Try again')} onPress={() => chat.loadAll().catch(() => {})} /> : <CBtn small icon="plus" title={$t('app.chat.screens.ChatListV2.new_chat', 'New chat')} onPress={() => navigation.navigate('NewChat')} />}</View>
        : <CCard style={{ paddingVertical: sky.space.xs, paddingHorizontal: sky.space.l }}>{rows.slice(0, drawn).map((c, i) => (
        <Pressable key={c.id} onPress={() => open(c)} accessibilityRole="button" accessibilityLabel={said(c)} style={({ pressed }) => [{ flexDirection: 'row', alignItems: 'center', gap: sky.space.md, minHeight: 64, paddingVertical: sky.space.md, borderTopWidth: i ? StyleSheet.hairlineWidth : 0, borderTopColor: sky.c.line }, pressed && { opacity: 0.85 }]}>
          <Face c={c} size={46} />
          <View style={{ flex: 1, minWidth: 0 }}>
            <View style={st_.line}>{c.pinned ? <View style={{ width: 8, height: 8, borderRadius: 4, backgroundColor: sky.c.accent }} accessibilityLabel={$t('app.chat.screens.ChatListV2.pinned', 'Pinned')} /> : null}<Text style={[sky.type.body, { color: sky.c.ink, fontWeight: '700', flex: 1, fontFamily: sky.font.body, textAlign: 'left' }]} numberOfLines={1}>{c.title}</Text><Text style={[sky.type.small, { color: c.unread > 0 ? sky.c.accent : sky.c.inkSoft, fontFamily: sky.font.body }]}>{when(c.last?.at)}</Text></View>
            <Text style={[sky.type.small, { color: sky.c.inkSoft, marginTop: 2, fontFamily: sky.font.body, textAlign: 'left' }]} numberOfLines={1}>{preview(c, newest[c.id], fx)}</Text>
          </View>
          {c.unread > 0 ? <View style={[st_.badge, { backgroundColor: sky.c.accent }]}><Text style={[st_.badgeT, { color: sky.c.onAccent }]}>{c.unread > 99 ? '99+' : c.unread}</Text></View> : null}
        </Pressable>))}</CCard>}
      <Pressable onPress={onClassic} accessibilityRole="button" hitSlop={8} style={{ alignSelf: 'center', paddingVertical: sky.space.md, paddingHorizontal: sky.space.l, marginTop: sky.space.sm }}><Text style={[sky.type.label, { color: sky.c.accent, fontWeight: '700', fontFamily: sky.font.body }]}>{$t('app.chat.screens.ChatListV2.classic', 'Classic view (folders, requests, archive)')}</Text></Pressable>
    </CScreen>
  );
  return (
    <CScreen onNearEnd={() => setDrawn(n => (n < rows.length ? n + 30 : n))}>
      <CTop title={$t('app.chat.screens.ChatListV2.title', 'Chats')} sub={$t('app.chat.screens.ChatListV2.sub', 'Private, end-to-end where your chat allows')} />
      <TextInput value={q} onChangeText={setQ} placeholder={$t('app.chat.screens.ChatListV2.search', 'Search chats')} placeholderTextColor={C.inkSoft} style={st_.search} accessibilityLabel={$t('app.chat.screens.ChatListV2.search', 'Search chats')} />
      {q ? null : <CBtn small icon="plus" title={$t('app.chat.screens.ChatListV2.new_chat', 'New chat')} onPress={() => navigation.navigate('NewChat')} />}
      {rows.length ? null : q ? <Text style={st_.empty}>{$t('app.chat.screens.ChatListV2.none_found', 'No chats match your search.')}</Text> : st.convs.length || read.got ? <Text style={st_.empty}>{$t('app.chat.screens.ChatListV2.empty', 'No chats yet. Start one from New chat.')}</Text> : <LoadState loading={read.wait} err={read.no ?? st.error} onRetry={read.again} />}
      {rows.slice(0, drawn).map(c => (
        <Pressable key={c.id} onPress={() => open(c)} accessibilityRole="button" accessibilityLabel={said(c)} style={({ pressed }) => [st_.row, pressed && { opacity: 0.85 }]}>
          <Face c={c} size={48} />
          <View style={{ flex: 1, minWidth: 0 }}>
            <View style={st_.line}><Text style={st_.title} numberOfLines={1}>{c.pinned ? '● ' : ''}{c.title}</Text>{flameOf(flames, c.id) ? <View style={st_.flame} accessibilityLabel={`${flameOf(flames, c.id)} ${$t('app.chat.screens.ChatListV2.flame_days', 'day Flame')}`}><Ev motionKey="hush.squad_streak" kind="shimmer"><Icon name="flame" size={13} color={C.lime} /></Ev><Text style={st_.flameT}>{flameOf(flames, c.id)}</Text></View> : null}<Text style={st_.time}>{when(c.last?.at)}</Text></View>
            <Text style={st_.preview} numberOfLines={1}>{preview(c, newest[c.id], fx)}</Text>
          </View>
          {c.unread > 0 ? <View style={st_.badge}><Text style={st_.badgeT}>{c.unread > 99 ? '99+' : c.unread}</Text></View> : null}
        </Pressable>
      ))}
      <Pressable onPress={onClassic} accessibilityRole="button" style={st_.classic}><Text style={st_.classicT}>{$t('app.chat.screens.ChatListV2.classic', 'Classic view (folders, requests, archive)')}</Text></Pressable>
    </CScreen>
  );
}

const st_ = liveSheet(() => StyleSheet.create({
  flame: { flexDirection: 'row', alignItems: 'center', gap: 2, marginLeft: S.xs },
  flameT: { ...T.small, color: C.ink, fontWeight: '700' } as any,
  search: { marginHorizontal: S.md, marginTop: S.sm, borderWidth: 1, borderColor: C.line, borderRadius: R.pill, backgroundColor: C.surface, color: C.ink, paddingHorizontal: S.md, paddingVertical: vsp(10), fontSize: vfs(15) },
  row: { flexDirection: 'row', alignItems: 'center', gap: S.md, paddingHorizontal: S.md, paddingVertical: S.md, backgroundColor: C.surface, borderBottomWidth: 1, borderBottomColor: C.line, minHeight: 64 },
  line: { flexDirection: 'row', alignItems: 'center', gap: S.sm },
  title: { ...T.body, color: C.ink, fontWeight: '700', flex: 1 } as any,
  time: { ...T.small, color: C.inkSoft } as any,
  preview: { ...T.small, color: C.inkSoft, marginTop: 2 } as any,
  badge: { minWidth: 22, height: 22, borderRadius: 11, backgroundColor: C.pink, alignItems: 'center', justifyContent: 'center', paddingHorizontal: vsp(6) },
  badgeT: { color: C.white, fontSize: vfs(12), fontWeight: '800' },
  empty: { ...T.body, color: C.inkSoft, textAlign: 'center', marginTop: S.xl } as any,
  classic: { alignItems: 'center', padding: S.md, marginTop: S.md },
  classicT: { color: C.violet, fontWeight: '700' },
}));
