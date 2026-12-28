// A chat brought from another chat app (features.waImport, OFF; owner's yes 16 Dec). The person picks the file they exported themselves; it is read on this phone and stays here (../oldChats).
// The other person is not told, nobody becomes a contact, and nothing in it can be answered.
import { vfs, vsp } from '../../theme/tokens';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { FlatList, Image, Pressable, Text, View } from 'react-native';
import * as DocumentPicker from 'expo-document-picker';
import { opening } from '../../lib/ownWindow';
import { t as $t, useConfig, useLimit, useSwitch } from '../../lib/config';
import { online } from '../../lib/api';
import { confirm } from '../../lib/dialog';
import { MoModal } from '../../lib/motion';
import { date, num, dateTime } from '../../lib/locale';
import { guessMe, sizeText, sortOf, type OldMsg } from '../../lib/waImport';
import { CBtn, CCard, CChip, CHeader, CNotReady, CRow, CScreen, CToggle, ct, useCToast } from '../ui';
import { CC } from '../theme';
import { inkOn } from '../../lib/contrast';
import { MoodVideo } from '../media';
import { VoicePlayer } from '../VoiceNote';
import { dropOld, keep, loadOld, NotAChat, oldFile, openExport, openOld, useOldChats, type Picked } from '../oldChats';

const K = 'app.chat.OldChats.';
const useOn = () => useSwitch('waImport') && online();

/** In the chat list: the old chats on this phone. Nothing while there are none. */
export function OldChatRows({ navigation }: { navigation: any }) {
  const on = useOn(); const items = useOldChats(s => s.items); useEffect(() => { if (on && !items) loadOld().catch(() => {}); }, [on, items]);
  if (!on || !items?.length) return null;
  return <View style={{ marginTop: 12 }}><Text style={[ct.h3, { marginBottom: 6 }]}>{$t(K + 'title', "Old chats from another app")}</Text>
    {items.map(c => <CRow key={c.id} icon="lock" title={c.title} sub={$t(K + 'row', "Old chat, read only")} onPress={() => navigation.navigate('HushOldChat', { id: c.id })} />)}</View>;
}
/** The way in, on Chats settings and Back up chats. */
export function BringChatRow({ navigation }: { navigation: any }) {
  return useOn() ? <CRow icon="chats" title={$t(K + 'bring', "Bring a chat from another app")} sub={$t(K + 'bring_sub', "Read your old messages here. Only you see them.")} onPress={() => navigation.navigate('HushOldImport')} /> : null;
}

export function HushOldImport({ navigation }: any) {
  const on = useOn(); const { toast, show } = useCToast(); const mb = useLimit('waImportMb' as any, 1024); const media = useConfig(s => (s.cfg.limits as any)?.waImportMedia !== false);
  const [busy, setBusy] = useState(false); const [p, setP] = useState<Picked | null>(null); const [me, setMe] = useState<string | null>(null); const [pics, setPics] = useState(true); const [voice, setVoice] = useState(true); const [part, setPart] = useState<number | null>(null);
  const stop = useRef(false), held = useRef<Picked | null>(null); useEffect(() => () => { stop.current = true; held.current?.done(); }, []);
  if (!on) return <CScreen><CHeader title={$t(K + 'bring', "Bring a chat from another app")} /><CNotReady what={$t(K + 'bring', "Bring a chat from another app")} why={$t(K + 'off', "This isn't available right now.")} featureKey="waImport" /></CScreen>;
  const why = (e: any) => show(e instanceof NotAChat ? (e.message === 'big' ? $t(K + 'big', "This file is too big.") : e.message === 'room' ? $t(K + 'room', "There isn't enough space on this device.") : $t(K + 'other', "This isn't an exported chat. In your other chat app choose Export chat, then pick that file.")) : $t(K + 'bad', "This file couldn't be read. Try exporting it again."), true);
  const close = () => { held.current?.done(); held.current = null; setP(null); setPart(null); };
  const choose = async () => {
    if (busy) return; const r = await (opening(), DocumentPicker).getDocumentAsync({ type: '*/*', copyToCacheDirectory: true }).catch(() => null); const f = r && !r.canceled ? r.assets[0] : null; if (!f) return;
    setBusy(true); await new Promise(x => setTimeout(x, 50));      // so "Reading" is drawn before the work begins
    try { const g = await openExport(f.uri, f.name ?? '', mb, media); if (stop.current) return g.done(); held.current = g; setP(g); setMe(guessMe(g.chat.people, g.title)); } catch (e) { why(e); } finally { setBusy(false); }
  };
  const add = async () => {
    if (!p || part !== null) return; stop.current = false; setPart(0);
    try { const id = await keep(p, { me, pictures: pics, voice }, setPart, () => stop.current); if (!id) return close(); held.current?.done(); held.current = null; navigation.replace('HushOldChat', { id }); } catch (e) { setPart(null); why(e); }
  };
  const nv = p?.files.filter(x => sortOf(x.name) === 'voice') ?? [], np = p?.files.filter(x => sortOf(x.name) !== 'voice') ?? []; const sum = (l: { size: number }[]) => sizeText(l.reduce((n, x) => n + x.size, 0));
  const line = (a: string, b: string) => <View key={a} style={{ flexDirection: 'row', justifyContent: 'space-between', gap: 12, paddingVertical: vsp(8) }}><Text style={ct.small}>{a}</Text><Text style={ct.h3}>{b}</Text></View>;
  return <View style={{ flex: 1 }}><CScreen>
    {!p ? <><CHeader title={$t(K + 'bring', "Bring a chat from another app")} sub={$t(K + 'yours', "It stays yours")} />
      <CCard><CRow icon="chats" title={$t(K + 's1', "1. In your other chat app, open the chat")} sub={$t(K + 's1b', "Menu, More, Export chat")} /><CRow icon="folder" title={$t(K + 's2', "2. Save the file")} sub={$t(K + 's2b', "With or without photos")} /><CRow icon="plus" title={$t(K + 's3', "3. Choose it here")} sub={$t(K + 's3b', "We read it on your device")} /></CCard>
      <CCard style={{ marginTop: 12 }}><Text style={ct.h3}>{$t(K + 'only', "Only you will see it")}</Text><Text style={[ct.small, { marginTop: 4 }]}>{$t(K + 'only_sub', "The other person is not told and gets nothing. It is kept on this device only. Signing out or removing the app deletes it.")}</Text></CCard>
      <CBtn style={{ marginTop: 16 }} title={busy ? $t(K + 'reading', "Reading") : $t(K + 'choose', "Choose the file")} disabled={busy} onPress={choose} /></>
      : <><CHeader title={p.title} sub={$t(K + 'from', "From another app")} onBack={part === null ? close : undefined} />
        <CCard>{line($t(K + 'messages', "Messages"), num(p.chat.msgs.length))}{line($t(K + 'pics', "Photos and videos"), num(np.length))}{line($t(K + 'voice', "Voice messages"), num(nv.length))}{line($t(K + 'first', "First message"), date(p.chat.first))}</CCard>
        {p.chat.cut ? <Text style={[ct.small, { marginTop: 8 }]}>{$t(K + 'cut', "This chat is very long. The first 2,00,000 messages are kept.")}</Text> : null}
        {p.chat.people.length > 1 ? <><Text style={[ct.h3, { marginTop: 16, marginBottom: 8 }]}>{$t(K + 'which', "Which one is you?")}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{p.chat.people.slice(0, 60).map(x => <CChip key={x} label={x} active={me === x} onPress={() => setMe(me === x ? null : x)} />)}</View></> : null}
        {np.length || nv.length ? <><Text style={[ct.h3, { marginTop: 16, marginBottom: 8 }]}>{$t(K + 'what', "What to bring")}</Text><CCard>
          {np.length ? <CRow icon="camera" title={$t(K + 'pics', "Photos and videos")} sub={$t(K + 'uses', "Uses {size}").replace('{size}', sum(np))} right={<CToggle value={pics} onChange={setPics} label={$t(K + 'pics', "Photos and videos")} />} /> : null}
          {nv.length ? <CRow icon="mic" title={$t(K + 'voice', "Voice messages")} sub={$t(K + 'uses', "Uses {size}").replace('{size}', sum(nv))} right={<CToggle value={voice} onChange={setVoice} label={$t(K + 'voice', "Voice messages")} />} /> : null}</CCard></> : null}
        {part === null ? <CBtn style={{ marginTop: 16 }} title={$t(K + 'add', "Add to LoopVib")} onPress={add} /> : <Text accessibilityLiveRegion="polite" style={[ct.small, { marginTop: 16, textAlign: 'center' }]}>{$t(K + 'adding', "Adding, {n}% done").replace('{n}', String(Math.round(part * 100)))}</Text>}
        <CBtn style={{ marginTop: 8 }} kind="ghost" title={$t(K + 'cancel', "Cancel")} onPress={() => { if (part === null) close(); else stop.current = true; }} /></>}
  </CScreen>{toast}</View>;
}

function Media({ id, m, mine }: { id: string; m: OldMsg; mine: boolean }) {
  const [uri, setUri] = useState<string | null>(null); const [big, setBig] = useState(false); const kind = sortOf(m.file!);
  useEffect(() => { let on = true, u: string | null = null; oldFile(id, m.file!).then(x => { u = x; if (on) setUri(x); else if (x?.startsWith('blob:')) URL.revokeObjectURL(x); }).catch(() => {}); return () => { on = false; if (u?.startsWith('blob:')) URL.revokeObjectURL(u); }; }, [id, m.file]);
  if (!uri) return <View style={{ width: kind === 'voice' ? 220 : 200, height: kind === 'voice' ? 40 : 200 }} />;
  if (kind === 'voice') return <VoicePlayer uri={uri} me={mine} />;
  const label = kind === 'video' ? $t(K + 'video', "Video. Open") : $t(K + 'photo', "Photo. Open");
  return <><Pressable accessibilityRole="button" accessibilityLabel={label} onPress={() => setBig(true)}>{kind === 'video' ? <View style={{ width: 200, height: 120, borderRadius: 12, backgroundColor: 'rgba(0,0,0,.45)', alignItems: 'center', justifyContent: 'center' }}><Text style={{ color: '#fff', fontWeight: '700' }}>{$t(K + 'play', "Play video")}</Text></View> : <Image source={{ uri }} style={{ width: 200, height: 200, borderRadius: 12 }} resizeMode="cover" />}</Pressable>
    <MoModal visible={big} transparent animationType="fade" onRequestClose={() => setBig(false)}><Pressable accessibilityRole="button" accessibilityLabel={$t(K + 'close', "Close")} onPress={() => setBig(false)} style={{ flex: 1, backgroundColor: 'rgba(0,0,0,.94)', justifyContent: 'center' }}>{big ? kind === 'video' ? <MoodVideo uri={uri} h={420} /> : <Image source={{ uri }} style={{ width: '100%', height: '80%' }} resizeMode="contain" /> : null}</Pressable></MoModal></>;
}

export function HushOldChat({ route, navigation }: any) {
  const id = String(route.params?.id ?? ''); const on = useOn(); const items = useOldChats(s => s.items); const c = items?.find(x => x.id === id); const { toast, show } = useCToast(); const [msgs, setMsgs] = useState<OldMsg[] | null>(null); const [gone, setGone] = useState(false);
  useEffect(() => { if (on && !items) loadOld().catch(() => {}); }, [on, items]);
  useEffect(() => { if (!on || !items) return; let live = true; openOld(id).then(m => { if (live) { if (m) setMsgs(m); else setGone(true); } }).catch(() => { if (live) setGone(true); }); return () => { live = false; }; }, [on, !items, id]);
  const rows = useMemo(() => (msgs ? [...msgs].reverse() : []), [msgs]); const group = (c?.people.length ?? 0) > 2;
  const drop = async () => { if (!await confirm({ title: $t(K + 'sure', "Delete this old chat?"), message: $t(K + 'sure_sub', "It is removed from this device. The chat in the other app stays."), ok: $t(K + 'delete', "Delete"), cancel: $t(K + 'cancel', "Cancel"), destructive: true })) return; try { await dropOld(id); navigation.goBack(); } catch { show($t(K + 'not', "It couldn't be deleted. Try again."), true); } };
  const title = c?.title ?? $t(K + 'title', "Old chats from another app");
  if (!on || gone || !msgs || !c) return <CScreen><CHeader title={title} />{!on || gone ? <CNotReady what={title} why={on ? $t(K + 'missing', "This old chat isn't on this device.") : $t(K + 'off', "This isn't available right now.")} featureKey="waImport" /> : <Text style={ct.small}>{$t(K + 'reading', "Reading")}</Text>}</CScreen>;
  return <View style={{ flex: 1 }}><CScreen scroll={false} grow bottom={0}><CHeader title={title} sub={$t(K + 'row', "Old chat, read only")} />
    <Text style={[ct.small, { textAlign: 'center', marginBottom: 8 }]}>{$t(K + 'range', "From another app, {a} to {b}").replace('{a}', date(c.first)).replace('{b}', date(c.last))}</Text>
    {!rows.length ? <Text style={[ct.small, { textAlign: 'center', marginTop: 24 }]}>{$t(K + 'none', "No messages in this old chat.")}</Text> : null}
    <FlatList inverted data={rows} keyExtractor={(_, i) => String(rows.length - i)} initialNumToRender={20} style={{ flex: 1 }} renderItem={({ item: m, index }) => { const mine = !!m.by && m.by === c.me; const day = date(m.at) !== (rows[index + 1] ? date(rows[index + 1].at) : '');
      return <View>{day ? <Text style={[ct.tiny, { textAlign: 'center', marginVertical: 10 }]}>{date(m.at)}</Text> : null}
        {!m.by ? <Text style={[ct.small, { textAlign: 'center', marginVertical: 6 }]}>{m.text}</Text> : <View style={{ alignSelf: mine ? 'flex-end' : 'flex-start', maxWidth: '84%', marginBottom: 6, borderRadius: 18, paddingHorizontal: vsp(13), paddingVertical: vsp(9), backgroundColor: mine ? CC.teal : CC.surface, borderWidth: mine ? 0 : 1, borderColor: CC.line }}>
          {group && !mine ? <Text style={[ct.tiny, { color: CC.teal, marginBottom: 2 }]}>{m.by}</Text> : null}{m.file ? <Media id={id} m={m} mine={mine} /> : null}
          {m.text ? <Text selectable style={{ color: mine ? inkOn(CC.teal) : CC.ink, fontSize: vfs(15), lineHeight: 21 }}>{m.text}</Text> : null}<Text style={{ alignSelf: 'flex-end', fontSize: vfs(11), marginTop: 2, color: mine ? inkOn(CC.teal) : CC.inkSoft }}>{dateTime(new Date(m.at), { hour: '2-digit', minute: '2-digit' })}</Text></View>}</View>; }} />
    <CBtn kind="ghost" style={{ marginVertical: 10 }} title={$t(K + 'drop', "Delete this old chat")} onPress={drop} /></CScreen>{toast}</View>;
}
