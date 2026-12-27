// Simple version, part 3 (owner, 13 Dec): the Hush "Updates" tab. Moods from contacts first, then the channels you follow. Alerts are under the bell.
// Same data and screens as before: StatusCompose, StatusView, MoodSettings, Channels, Channel.
import { vsp } from '../../theme/tokens';
import React, { useCallback, useEffect, useState } from 'react';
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
import { CBtn, CCard, CHeader, CIconBtn, CRow, CScreen, CTop, ct, when } from '../ui';
import { moodPeople } from '../inbox'; import { MoodPeople, MyMoodRow } from '../MoodPeople';
import { chat, Status, useChat } from '../useChat';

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
  const { mine, others } = moodPeople(list, me?.id);
  const add = () => navigation.navigate('StatusCompose'); const view = (s: Status) => navigation.navigate('StatusView', { id: s.id });
  const title = useLexTitle($t(K + 'updates', 'Updates'));   // the same word as the tab (plain names list)
  const tools = <View style={{ flexDirection: 'row', gap: S.sm }}>
        <CIconBtn size={44} name="gear" label={$t(K + 'who_sees', 'Who can see my Moods')} onPress={() => navigation.navigate('MoodSettings')} />
        <CIconBtn size={44} name="camera" label={$t(K + 'add', 'Add a Mood')} onPress={add} /></View>;
  return (
    <CScreen onRefresh={() => Promise.all([chat.loadStatuses(), load()])}>
      {navigation.getState?.()?.type === 'tab' ? <CTop title={title} right={tools} /> : <CHeader title={title} right={tools} />}
      <OfflineNote what="Moods" />
      <CCard style={{ marginBottom: S.lg, paddingVertical: vsp(6) }}>
        <MyMoodRow name={me?.name ?? ''} hue={me?.hue ?? 180} mine={mine} onOpen={view} onAdd={add} />
        <MoodPeople list={list} me={me?.id} onOpen={view} />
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
