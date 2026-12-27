// Simple version, part 3 (owner, 13 Dec): the Hush "Updates" tab. Moods from contacts first, then the channels you follow. Alerts are under the bell.
// Same data and screens as before: StatusCompose, StatusView, MoodSettings, Channels, Channel.
import { vsp } from '../../theme/tokens';
import React, { useCallback, useEffect, useState } from 'react';
import { HOLDS } from '../../lib/holds';
import { Pressable, Text, View } from 'react-native';
import { call, useSession } from '../../lib/api';
import { t as $t, useFeature } from '../../lib/config';
import { useOutbox } from '../../lib/outbox';
import { S } from '../../theme/tokens';
import { HushSponsoredRow } from '../../components/Sponsored';
import { OfflineNote } from '../OfflineNote';
import { PartEnd } from '../PartEnd';
import { CC } from '../theme';
import { ChatIcon } from '../ChatIcon';
import { useLexTitle } from '../../lib/lexicon';
import { CAvatar, CBtn, CCard, CHeader, CIconBtn, CRow, CScreen, CTop, ct, when } from '../ui';
import { moodPeople } from '../inbox';
import { chat, CUser, Status, useChat } from '../useChat';

const K = 'app.chat.screens.UpdatesSimple.';
type Chan = { id: string; name: string; subscribers: number; lastPostAt: number | null; muted: boolean };

export default function UpdatesSimple({ navigation }: any) {
  const list = useChat(s => s.statuses); const me = useSession(s => s.accounts.find(a => a.id === s.activeId)); useOutbox(s => s.items);
  const chansOn = useFeature('broadcastChannels'); const [chans, setChans] = useState<Chan[] | null>(null); const [err, setErr] = useState(false);
  const load = useCallback(() => {
    if (!chansOn) return Promise.resolve();
    return call<{ owned: Chan[]; subscribed: Chan[] }>('GET', '/channels/mine').then(r => { setChans([...r.owned, ...r.subscribed.filter(x => !r.owned.some(o => o.id === x.id))].sort((a, b) => (b.lastPostAt ?? 0) - (a.lastPostAt ?? 0))); setErr(false); }).catch(() => setErr(true));
  }, [chansOn]);
  useEffect(() => { load(); return navigation.addListener?.('focus', () => { load(); chat.loadStatuses().catch(() => {}); }); }, [navigation, load]);
  const { mine, others } = moodPeople(list, me?.id); const sending = chat.pendingStatuses();
  const add = () => navigation.navigate('StatusCompose'); const view = (s: Status) => navigation.navigate('StatusView', { id: s.id });
  const stuck = sending.find(s => s.failed);
  const title = useLexTitle($t(K + 'updates', 'Updates'));   // the same word as the tab (plain names list)
  const tools = <View style={{ flexDirection: 'row', gap: S.sm }}>
        <CIconBtn size={44} name="gear" label={$t(K + 'who_sees', 'Who can see my Moods')} onPress={() => navigation.navigate('MoodSettings')} />
        <CIconBtn size={44} name="camera" label={$t(K + 'add', 'Add a Mood')} onPress={add} /></View>;
  return (
    <CScreen onRefresh={() => Promise.all([chat.loadStatuses(), load()])}>
      {navigation.getState?.()?.type === 'tab' ? <CTop title={title} right={tools} /> : <CHeader title={title} right={tools} />}
      <OfflineNote what="Moods" />
      <CCard style={{ marginBottom: S.lg }}>
        <Pressable {...HOLDS} onPress={mine.length ? () => view(mine[0]) : add} accessibilityRole="button" accessibilityLabel={mine.length ? $t(K + 'see_mine', 'See my Mood') : $t(K + 'add', 'Add a Mood')} style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 64 }}>
          <Face name={me?.name ?? ''} h={me?.hue ?? 180} ring={mine.length > 0} />
          <View style={{ flex: 1 }}><Text style={ct.h3}>{$t(K + 'my_mood', 'My Mood')}</Text>
            <Text style={[ct.small, stuck && { color: CC.coral }]}>{stuck ? stuck.failed : sending.length ? $t(K + 'sending', 'Sending…') : mine.length ? when(mine[0].at) : $t(K + 'tap_add', 'Tap to share a photo, video or words')}</Text></View>
          <CIconBtn size={44} name="plus" label={$t(K + 'add', 'Add a Mood')} onPress={add} />
        </Pressable>
        {others.map(s => { const by = s.by as CUser; return (
          <Pressable key={s.id} onPress={() => view(s)} accessibilityRole="button" accessibilityLabel={`${by.name}, ${when(s.at)}`} style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 64, borderTopWidth: 1, borderTopColor: CC.line }}>
            <Face name={by.name} h={by.hue} ring />
            <View style={{ flex: 1 }}><Text style={ct.h3} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{by.name}</Text><Text style={ct.small}>{when(s.at)}</Text></View>
          </Pressable>); })}
        {!others.length ? <PartEnd part="statuses" none={<Text style={[ct.small, { paddingVertical: S.md }]}>{$t(K + 'none', 'When your contacts share a Mood, it shows here for a day.')}</Text>} /> : null}
      </CCard>
      {list.length ? <HushSponsoredRow place="hush_moods" /> : null}
      {chansOn ? <>
        <Text style={[ct.h3, { marginBottom: S.sm }]} accessibilityRole="header">{$t(K + 'channels', 'Channels')}</Text>
        <CCard>
          {(chans ?? []).map(c => <CRow key={c.id} icon="speaker" title={c.name} sub={c.lastPostAt ? when(c.lastPostAt) : `${c.subscribers} ${$t(K + 'followers', 'followers')}`} onPress={() => navigation.navigate('Channel', { id: c.id })} />)}
          {err ? <Text accessibilityRole="alert" style={[ct.small, { color: CC.coral, marginBottom: S.sm }]}>{$t(K + 'channels_failed', 'Channels could not be loaded.')}</Text> : chans && !chans.length ? <Text style={[ct.small, { marginBottom: S.sm }]}>{$t(K + 'no_channels', 'Follow a channel to get its news here.')}</Text> : null}
          <CBtn small kind="ghost" icon={err ? undefined : 'search'} title={err ? $t(K + 'retry', 'Try again') : $t(K + 'find', 'Find channels')} onPress={err ? () => { load(); } : () => navigation.navigate('Channels')} />
        </CCard></> : null}
    </CScreen>
  );
}
function Face({ name, h, ring }: { name: string; h: number; ring?: boolean }) {
  return <View style={{ padding: vsp(2), borderRadius: 999, borderWidth: 2, borderColor: ring ? CC.teal : 'transparent' }}><CAvatar name={name} h={h} size={46} /></View>;
}
