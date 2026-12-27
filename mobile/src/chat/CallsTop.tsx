// R171 Hush Calls (features.callsHub, OFF): the top of the Calls page — voice, video, link and plan in one row, the planned calls, and your favourites.
// No new call system: the link is Call links (its own switch), planning is the plan card (callSchedule) or the Calendar, favourites are the 1:1 chats you pinned.
// No keypad: Hush calls go to people, not phone numbers.
import { vfs } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import { ListSkeleton } from '../lib/motion';
import { t as $t, useConfig } from '../lib/config';
import { call } from '../lib/api';
import { useChat } from './useChat';
import { PartEnd } from './PartEnd';
import { CCard, CBtn, CAvatar, CIconBtn, CInput, CRow, ct } from './ui';
import { CC } from './theme';
import { useSkyline } from '../theme/skylineHooks';
import { mainOf } from '../theme/skyline';
import { LOOP_ROW } from './loopRoom';
import { ChatIcon, type ChatIconName } from './ChatIcon';
import { useShown, useVaultView } from './vault';
import { shownChat } from '../lib/vaultRules';
import { itemId, useCatalogOn } from '../lib/catalog10k';
import { pageOpen } from '../lib/openDoor';
import { whenWords } from './CallPlanCard';

export const favourites = (convs: any[], vault: { on: boolean; ready: boolean; ids: readonly string[] }) => convs.filter(c => shownChat(vault, c.id) && c.pinned && !c.group && !c.request && !c.archived && c.members?.[0]).slice(0, 8);
export const useCallsHub = () => useConfig(s => (s.cfg.features as any)?.callsHub === true);
export const usePlans = () => useConfig(s => (s.cfg.features as any)?.callSchedule === true && (s.cfg.features as any)?.calls !== false);

export function CallsTop({ navigation }: { navigation: any }) {
  const on = useCallsHub(), planOn = usePlans(); const linksOn = useConfig(s => (s.cfg.features as any)?.callLinks === true);
  const calOn = [useCatalogOn(itemId(35, 1, 1), 'hush'), useConfig(c => pageOpen(c.cfg as any, 'Calendar'))].every(Boolean);      // the Calendar's own switch (planner M035 "event"), and its page
  const vault = useVaultView(); const convs = useChat(s => s.convs), friends = useChat(s => s.friends); const favs = favourites(convs, vault);      // a vaulted chat never shows while the vault is shut
  const [pick, setPick] = useState<'audio' | 'video' | null>(null); const [q, setQ] = useState('');
  const sky = useSkyline('hush'), look = sky && mainOf(sky.c).loop ? { fill: mainOf(sky.c).fill, ink: mainOf(sky.c).ink, rest: sky.c.surface2 } : null;
  if (!on) return null;
  const cell = (icon: ChatIconName, word: string, label: string, onPress: () => void, sel = false) => <Pressable accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ selected: sel }} onPress={onPress}
    style={{ flex: 1, minHeight: 72, borderRadius: look ? 26 : 18, alignItems: 'center', justifyContent: 'center', gap: 6, backgroundColor: sel ? look?.fill ?? CC.teal : look?.rest ?? CC.tealSoft }}><ChatIcon name={icon} size={24} color={sel ? look?.ink ?? '#fff' : look ? CC.ink : CC.teal} /><Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={{ fontWeight: '700', fontSize: vfs(13), color: sel ? look?.ink ?? '#fff' : CC.ink }}>{word}</Text></Pressable>;
  const start = (m: 'audio' | 'video') => setPick(p => (p === m ? null : m)); const s = q.trim().toLowerCase();
  const list = friends.filter(f => `${f.name} ${f.handle}`.toLowerCase().includes(s) && !convs.some(c => !c.group && c.members?.[0]?.id === f.id && !shownChat(vault, c.id))).slice(0, 40);
  return (
    <CCard style={{ marginBottom: 12, gap: 10 }}>
      <View style={{ flexDirection: 'row', gap: 8 }}>
        {cell('phone', $t('app.chat.CallsTop.voice', 'Voice'), $t('app.chat.CallsTop.voice_l', 'Start a voice call'), () => start('audio'), pick === 'audio')}
        {cell('video', $t('app.chat.CallsTop.video', 'Video'), $t('app.chat.CallsTop.video_l', 'Start a video call'), () => start('video'), pick === 'video')}
        {linksOn ? cell('link', $t('app.chat.CallsTop.link_w', 'Link'), $t('app.chat.CallsTop.link', 'Call link'), () => navigation.navigate('CallLinks')) : null}
        {planOn || calOn ? cell('clock', $t('app.chat.CallsTop.plan_w', 'Plan'), $t('app.chat.CallsTop.plan', 'Plan a call'), () => navigation.navigate(planOn ? 'CallPlanNew' : 'Calendar')) : null}
      </View>
      {pick ? <View>
        {friends.length > 8 ? <CInput value={q} onChangeText={setQ} placeholder={$t('app.chat.CallPeople.find', 'Find a friend')} accessibilityLabel={$t('app.chat.CallPeople.find', 'Find a friend')} /> : null}
        {list.map(f => <CRow key={f.id} lead={<CAvatar name={f.name} h={f.hue ?? 180} size={40} uri={f.avatar} />} title={f.name} sub={f.handle} onPress={() => { setPick(null); navigation.navigate('Call', { peer: f, media: pick }); }} right={<ChatIcon name={pick === 'video' ? 'video' : 'phone'} size={22} color={CC.teal} />} />)}
        {list.length ? null : friends.length ? <Text style={ct.small}>{$t('app.chat.CallsTop.no_match', 'No friend with that name.')}</Text>
          : <PartEnd part="friends" none={<CBtn small title={$t('app.chat.screens.Parity.find_people', 'Find people')} onPress={() => navigation.navigate('HushFriendsPage')} />} />}
      </View> : null}
      {favs.length ? <>
        <Text style={ct.small}>{$t('app.chat.CallsTop.favourites', 'Favourites · your pinned chats')}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 12 }}>
          {favs.map(c => { const p = c.members[0];
            return <Pressable key={c.id} accessibilityRole="button" accessibilityLabel={`${$t('app.chat.CallsTop.call', 'Call')} ${p.name}`} onPress={() => navigation.navigate('Call', { peer: p, media: 'audio' })} style={{ alignItems: 'center', width: 64 }}>
              <CAvatar name={p.name ?? '?'} h={p.hue ?? 180} size={look ? LOOP_ROW.face : 44} uri={p.avatar} /><Text style={ct.tiny} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{p.name}</Text></Pressable>; })}
        </View></> : null}
    </CCard>
  );
}

/** The calls still to come in all my chats (GET /me/planned-calls). A tap opens the chat with the card. */
export function PlannedCalls({ navigation }: { navigation: any }) {
  const [rows, setRows] = useState<any[] | null>(null); const [err, setErr] = useState(''); const convs = useChat(s => s.convs); const shown = useShown();
  const load = () => { setErr(''); call<{ items: any[] }>('GET', '/me/planned-calls').then(r => setRows(r.items)).catch(e => setErr(e?.message ?? '')); }; useEffect(load, []);
  if (err) return <CCard style={{ gap: 8 }}><Text style={ct.small}>{err}</Text><CBtn small kind="ghost" title={$t('app.chat.screens.Parity.calls_again', 'Try again')} onPress={load} /></CCard>;
  if (!rows) return <ListSkeleton hush rows={2} label={$t('app.chat.screens.Parity.calls_loading', 'Loading calls')} />;
  const list = rows.filter(r => shown(r.convId)).map(r => ({ r, c: convs.find(c => c.id === r.convId) })).filter(x => x.c);
  return <>{list.map(({ r, c }) => <CRow key={r.id} icon={r.media === 'video' ? 'video' : 'phone'} title={r.title || c!.title} sub={`${r.title ? `${c!.title} · ` : ''}${whenWords(r.startsAt)}${r.repeat === 'weekly' ? ` · ${$t('app.chat.CallsTop.weekly', 'every week')}` : ''}`}
    onPress={() => navigation.navigate('ChatRoom', { id: r.convId })} right={r.remindMin ? <ChatIcon name="bell" size={20} color={CC.teal} /> : undefined} />)}
    {list.length ? null : <View style={{ gap: 10 }}><Text style={ct.small}>{$t('app.chat.CallsTop.no_plans', 'No planned calls.')}</Text><CBtn small title={$t('app.chat.CallsTop.plan', 'Plan a call')} onPress={() => navigation.navigate('CallPlanNew')} /></View>}</>;
}
/** The button beside a name: calls back the same way. */
export const CallBack = ({ name, media, onPress }: { name: string; media: string; onPress: () => void }) => <CIconBtn size={44} tint={CC.teal} name={media === 'video' ? 'video' : 'phone'} onPress={onPress}
  label={`${media === 'video' ? $t('app.chat.screens.Parity.video_call_to', 'Video call') : $t('app.chat.screens.Parity.voice_call_to', 'Voice call')}: ${name}`} />;
