// Who is on the call, and bringing another person in (preview screens 3, 35, 36; callAddPeople, OFF). The server checks everything again (call_parts.py, group_call_rooms.py).
import { vfs, vsp } from '../theme/tokens';
import { liveSheet } from '../theme/liveSheet';
import { useLowEdge } from '../lib/lowEdge';
import React, { useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { t as $t } from '../lib/config';
import { useKeyboardLift } from '../lib/useKeyboardLift';
import { useChat } from './useChat';
import { usePart } from './PartEnd';
import { CAvatar } from './ui';
import { ChatIcon, type ChatIconName } from './ChatIcon';
import { loopWorn } from '../theme/skyline';
import { roomShapes, SHEET_SHAPES } from './loopRoom';

export type Seat = { id: string; name: string; hue?: number; note: string; muted?: boolean; camOff?: boolean; video?: boolean };
const Small = ({ title, onPress, main, busy }: { title: string; onPress: () => void; main?: boolean; busy?: boolean }) => <Pressable accessibilityRole="button" disabled={busy} onPress={onPress} style={[st.small, main && { backgroundColor: '#fff' }]}>{busy ? <ActivityIndicator color={main ? '#1F5CFF' : '#fff'} /> : <Text style={{ color: main ? '#1F5CFF' : '#fff', fontWeight: '800' }}>{title}</Text>}</Pressable>;
const Sheet = ({ title, onClose, right, children }: { title: string; onClose: () => void; right?: React.ReactNode; children: React.ReactNode }) => { const up = useKeyboardLift(), low = useLowEdge(18); return <View style={[st.sheet, up ? { bottom: up + 8, maxHeight: '50%' } : { bottom: low }]} accessibilityViewIsModal>{/* above the keyboard: with few friends found the sheet is short, and the box you type in was under it */}
  <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: 8 }}><Text accessibilityRole="header" style={{ flex: 1, color: '#fff', fontSize: vfs(18), fontWeight: '800' }}>{title}</Text>{right}<IconBtn icon="close" label={$t('app.chat.CallParts.close', 'Close')} onPress={onClose} /></View>{children}</View>; };
const IconBtn = ({ icon, label, onPress }: { icon: ChatIconName; label: string; onPress: () => void }) => <Pressable accessibilityRole="button" accessibilityLabel={label} onPress={onPress} style={st.icon}><ChatIcon name={icon} size={20} color="#fff" /></Pressable>;

/** Pick a friend to bring in. `not`: whoever is on the call already. */
export function AddToCall({ not, onAdd, onClose }: { not: string[]; onAdd: (id: string) => Promise<unknown>; onClose: () => void }) {
  const friends = useChat(s => s.friends), read = usePart('friends'); const [q, setQ] = useState(''); const [busy, setBusy] = useState<string | null>(null); const [err, setErr] = useState('');
  const list = friends.filter(f => !not.includes(f.id) && `${f.name} ${f.handle}`.toLowerCase().includes(q.trim().toLowerCase())).slice(0, 60);
  const add = (id: string) => { setBusy(id); setErr(''); onAdd(id).catch(e => setErr(e?.message ?? '')).finally(() => setBusy(null)); };
  return <Sheet title={$t('app.chat.CallPeople.add', 'Add a person')} onClose={onClose}>
    {friends.length > 8 ? <TextInput value={q} onChangeText={setQ} placeholder={$t('app.chat.CallPeople.find', 'Find a friend')} placeholderTextColor="rgba(255,255,255,.7)" accessibilityLabel={$t('app.chat.CallPeople.find', 'Find a friend')} style={st.find} /> : null}
    {err ? <Text style={st.err} accessibilityLiveRegion="polite">{err}</Text> : null}
    <ScrollView style={{ maxHeight: 300 }} keyboardShouldPersistTaps="handled">{list.map(f => <View key={f.id} style={st.row}><CAvatar name={f.name} h={f.hue ?? 190} size={40} /><Text numberOfLines={1} style={st.name}>{f.name}</Text><Small main title={$t('app.chat.CallPeople.add_one', 'Add')} busy={busy === f.id} onPress={() => { if (!busy) add(f.id); }} /></View>)}
      {list.length ? null : <Text style={st.note}>{friends.length || read.got ? $t('app.chat.CallPeople.nobody', 'No friend to add here.') : read.no ?? $t('app.chat.screens.HushSettings.loading', 'Loading…')}</Text>}
      {!friends.length && read.no ? <Small title={$t('app.components.UI.try_again', 'Try again')} onPress={read.again} /> : null}</ScrollView></Sheet>;
}

/** Screen 35. Everyone sees who is here; the host also lets people in, mutes all and locks. */
export function CallPeople({ seats, waiting, away, host, locked, rooms, onAdd, onLetIn, onRing, onMuteAll, onLock, onClose }: { seats: Seat[]; waiting: { id: string; name: string }[]; away: { id: string; name: string; hue?: number }[]; host: boolean; locked: boolean; rooms: boolean;
  onAdd: () => void; onLetIn: (id: string) => void; onRing: (id: string) => Promise<unknown>; onMuteAll: () => void; onLock: () => void; onClose: () => void }) {
  const [rung, setRung] = useState<Record<string, string>>({});
  const ring = (id: string) => onRing(id).then((r: any) => setRung(x => ({ ...x, [id]: r?.asked ? $t('app.chat.CallPeople.asked', 'Has to join the group first') : $t('app.chat.CallPeople.ringing', 'Ringing') }))).catch(e => setRung(x => ({ ...x, [id]: e?.message ?? '' })));
  return <Sheet title={`${seats.length} ${$t('app.chat.CallPeople.on_call', 'on this call')}`} onClose={onClose} right={locked ? undefined : <IconBtn icon="plus" label={$t('app.chat.CallPeople.add', 'Add a person')} onPress={onAdd} />}>
    <ScrollView style={{ maxHeight: 330 }}>
      {waiting.length ? <Text style={st.head}>{$t('app.chat.CallPeople.waiting', 'Waiting to join')}</Text> : null}
      {waiting.map(w => <View key={w.id} style={st.row}><CAvatar name={w.name} h={190} size={40} /><Text numberOfLines={1} style={st.name}>{w.name}</Text><Small main title={$t('app.chat.CallPeople.let_in', 'Let in')} onPress={() => onLetIn(w.id)} /></View>)}
      {seats.map(x => <View key={x.id} style={st.row} accessible accessibilityLabel={`${x.name}, ${x.note}${x.muted ? `, ${$t('app.chat.CallPeople.mic_off', 'microphone off')}` : ''}`}><CAvatar name={x.name} h={x.hue ?? 190} size={40} />
        <View style={{ flex: 1 }}><Text numberOfLines={1} style={st.name}>{x.name}</Text><Text style={st.note}>{x.note}</Text></View>
        {x.video ? <ChatIcon name="video" size={20} color={x.camOff ? 'rgba(255,255,255,.35)' : '#fff'} /> : null}<ChatIcon name={x.muted ? 'micOff' : 'mic'} size={20} color="#fff" /></View>)}
      {locked ? <Text style={[st.note, { marginTop: 8 }]}>{$t('app.chat.CallPeople.is_locked', 'This call is locked. Nobody else can join.')}</Text> : null}
      {away.length ? <Text style={st.head}>{$t('app.chat.CallPeople.away', 'Not on the call')}</Text> : null}
      {away.map(a => <View key={a.id} style={st.row}><CAvatar name={a.name} h={a.hue ?? 190} size={40} /><View style={{ flex: 1 }}><Text numberOfLines={1} style={st.name}>{a.name}</Text>{rung[a.id] ? <Text style={st.note} accessibilityLiveRegion="polite">{rung[a.id]}</Text> : null}</View>{locked ? null : <Small title={$t('app.chat.CallPeople.ring', 'Ring')} onPress={() => { ring(a.id); }} />}</View>)}
    </ScrollView>
    {host && rooms ? <View style={{ flexDirection: 'row', gap: 8, marginTop: 10 }}><Small title={$t('app.chat.CallPeople.mute_all', 'Mute all')} onPress={onMuteAll} /><Small main={locked} title={locked ? $t('app.chat.CallPeople.unlock', 'Unlock the call') : $t('app.chat.CallPeople.lock', 'Lock the call')} onPress={onLock} /></View> : null}
  </Sheet>;
}
const st = liveSheet(() => StyleSheet.create(roomShapes({
  sheet: { position: 'absolute', left: 10, right: 10, bottom: 18, zIndex: 8, maxHeight: '78%', borderRadius: 26, padding: vsp(16), backgroundColor: '#14276E', borderWidth: 1, borderColor: 'rgba(255,255,255,.25)' },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 58 }, name: { color: '#fff', fontWeight: '700', fontSize: vfs(16), flexGrow: 1, flexShrink: 1 }, note: { color: 'rgba(255,255,255,.82)', fontSize: vfs(14) }, head: { color: '#fff', fontWeight: '800', marginTop: 10 }, err: { color: '#FFC9C9', fontWeight: '700', marginBottom: 6 },
  small: { minHeight: 44, minWidth: 64, borderRadius: 22, paddingHorizontal: vsp(16), alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(255,255,255,.2)' }, icon: { width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(255,255,255,.2)' },
  find: { minHeight: 46, borderRadius: 16, paddingHorizontal: vsp(14), marginBottom: 8, color: '#fff', backgroundColor: 'rgba(255,255,255,.16)', fontSize: vfs(16) },
}, loopWorn(), SHEET_SHAPES)));
