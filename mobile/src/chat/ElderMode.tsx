// Elder Mode (owner 16 Dec, yes to the preview page; switch elderMode, OFF): four big buttons, RAJI and the emergency number. The person's own
// choice. It opens the pages that are already there (chat list, calls, RAJI, Help); nothing is removed, and the full app is one tap away.
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useRef, useState } from 'react';
import { useIsFocused } from '@react-navigation/native';
import { Image, Linking, Pressable, Text, View } from 'react-native';
import * as Speech from 'expo-speech';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { call, online, useSession } from '../lib/api';

import { useElder, loadElder, saveElder, type Elder } from '../lib/elder';
import { elderHome, partOfDay, toRead } from '../lib/elderRules';
import { showUrl } from '../lib/showUrl';
import { hushUnreadChats } from '../lib/counts';
import { HushLock, HushLockInline } from '../components/HushLock';
import { a11yPrefs, setA11y } from '../theme/appearance';
import { callsPath } from './callList';
import ChatListSimple from './screens/ChatListSimple';
import { ChatIcon, type ChatIconName } from './ChatIcon';
import { CC } from './theme';
import { CAvatar, CBtn, CCard, CHeader, CInput, CRow, CScreen, CToggleRow, ct, useCToast, when } from './ui';
import { FieldRow } from '../components/FieldRow';
import { chat, useChat } from './useChat';
import { PartEnd } from './PartEnd';
import { useShown, useVaultForCounts } from './vault';
import { date } from '../lib/locale';

const SHIELD: string = ['Family', 'Shield'].join('');      // Family Scam Shield's own page (vibeloop8); the row is there only when the page is
const day = () => date(Date.now(), { weekday: 'long', day: 'numeric', month: 'long' });
const ring = (n: string) => Linking.openURL(`tel:${n}`).catch(() => {});
// the 20 s refresh runs only while this page is in front (it kept the realme busy from under other pages, 21 Dec)
const useBack = () => { const here = useIsFocused(); useEffect(() => { if (!here) return; if (useChat.getState().ready) chat.refreshConvs().catch(() => {}); else chat.ensure(); const t = setInterval(() => chat.refreshConvs().catch(() => {}), 20000); return () => clearInterval(t); }, [here]); };

function Big({ icon, word, sub, onPress }: { icon?: ChatIconName; word: string; sub?: string; onPress: () => void }) {
  return <Pressable accessibilityRole="button" accessibilityLabel={sub ? `${word}. ${sub}` : word} onPress={onPress} style={({ pressed }) => ({ width: '48%', minHeight: 132, borderRadius: 26, padding: vsp(14), alignItems: 'center', justifyContent: 'center', gap: 8, backgroundColor: CC.surface, borderWidth: 2, borderColor: CC.line, opacity: pressed ? 0.7 : 1 })}>
    {icon ? <ChatIcon name={icon} size={38} color={CC.teal} /> : null}
    <Text style={{ fontSize: vfs(22), fontWeight: '800', color: CC.ink, textAlign: 'center' }} numberOfLines={2}>{word}</Text>{sub ? <Text style={{ fontSize: vfs(15), color: CC.inkSoft, textAlign: 'center', alignSelf: 'stretch' }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{sub}</Text> : null}</Pressable>;
}
const Grid = ({ children }: { children: React.ReactNode }) => <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', rowGap: 14, marginBottom: 14 }}>{children}</View>;

export function ElderHome({ navigation }: any) {
  useBack(); const careOn = useSwitch('elderCare'); const vaultIds = useVaultForCounts(); const d = useElder(s => s.d); const convs = useChat(s => s.convs), shown = useShown(); const raji = useSwitch('rji'); const callsOn = useConfig(s => (s.cfg.features as any)?.calls !== false);
  const name = useSession(s => s.accounts.find(a => a.id === s.activeId)?.name ?? ''); const [last, setLast] = useState<any>(null);
  useEffect(() => { if (callsOn && online()) call<any[]>('GET', callsPath('all')).then(r => setLast(r.find(x => x.peer) ?? null)).catch(() => {}); }, [callsOn]);
  const n = hushUnreadChats(convs, vaultIds); const part = partOfDay(new Date().getHours());
  const hi = part === 'morning' ? $t('app.chat.ElderMode.morning', 'Good morning') : part === 'afternoon' ? $t('app.chat.ElderMode.afternoon', 'Good afternoon') : $t('app.chat.ElderMode.evening', 'Good evening');
  const go = (page: string) => navigation.navigate('ElderMode', { page });
  return <CScreen bottom={40}><View style={{ paddingVertical: vsp(10) }}><Text accessibilityRole="header" style={{ fontSize: vfs(28), fontWeight: '800', color: CC.ink }}>{hi}{name ? `, ${name.split(' ')[0]}` : ''}</Text><Text style={{ fontSize: vfs(16), color: CC.inkSoft, marginTop: 4 }}>{day()}</Text></View>
    <Grid>{callsOn ? <Big icon="phone" word={$t('app.chat.ElderMode.call', 'Call')} onPress={() => go('call')} /> : null}
      <Big icon="chats" word={$t('app.chat.ElderMode.messages', 'Messages')} sub={n ? `${n} ${$t('app.chat.ElderMode.new', 'new')}` : undefined} onPress={() => go('messages')} />
      <Big icon="camera" word={$t('app.chat.ElderMode.photos', 'Photos')} onPress={() => go('photos')} /><Big icon="shield" word={$t('app.chat.ElderMode.help', 'Help')} onPress={() => go('help')} /></Grid>
    {callsOn && last && shown(d?.people.find(p => p.id === last.peer.id)?.convId ?? convs.find(c => !c.group && c.members?.[0]?.id === last.peer.id)?.id) ? <HushLockInline><CCard style={{ marginBottom: 14, gap: 10 }}><CRow lead={<CAvatar name={last.peer.name} h={last.peer.hue ?? 180} size={48} uri={last.peer.avatar} />} title={last.peer.name} sub={`${last.status === 'missed' && last.direction !== 'out' ? $t('app.chat.ElderMode.missed', 'Missed call') : $t('app.chat.ElderMode.last_call', 'Last call')} · ${when(last.startedAt)}`} />
      <CBtn title={$t('app.chat.ElderMode.call_back', 'Call back')} icon="phone" onPress={() => navigation.navigate('Call', { peer: last.peer, media: 'audio' })} /></CCard></HushLockInline> : null}
    {careOn ? <View style={{ marginBottom: 14 }}><CBtn title={$t('app.chat.ElderMode.care', 'Medicine and “I reached home”')} icon="clock" onPress={() => navigation.navigate('ElderCare')} /></View> : null}
    {raji ? <CBtn title={$t('app.chat.ElderMode.speak', 'Speak to RAJI')} icon="mic" onPress={() => navigation.navigate('RjiAi')} /> : null}</CScreen>;
}

/** The home of both sides while Elder Mode is on for this person. */
export const withElder = (Comp: React.ComponentType<any>) => function ElderGate(p: any) {
  const on = useSwitch('elderMode'); const d = useElder(s => s.d), full = useElder(s => s.full); const who = useSession(s => s.activeId);
  useEffect(() => { if (on && who) loadElder().catch(() => {}); }, [on, who]);
  return elderHome(on, d, full) ? <ElderHome {...p} /> : <Comp {...p} />;
};

function Call({ navigation }: any) {
  const d = useElder(s => s.d), convs = useChat(s => s.convs), shown = useShown(); const people = (d?.people ?? []).filter(p => shown(p.convId)); const no = d?.emergency ?? '112';
  const peer = (p: Elder['people'][number]) => convs.find(c => c.id === p.convId)?.members?.[0] ?? p;
  return <CScreen bottom={40}><CHeader title={$t('app.chat.ElderMode.who', 'Who do you want to call?')} />
    {people.length ? <Grid>{people.map(p => <Pressable key={p.id} accessibilityRole="button" accessibilityLabel={`${$t('app.chat.ElderMode.call', 'Call')} ${p.name}${p.label ? `, ${p.label}` : ''}`} onPress={() => navigation.navigate('Call', { peer: peer(p), media: 'audio' })} style={({ pressed }) => ({ width: '48%', minHeight: 150, borderRadius: 26, padding: vsp(12), alignItems: 'center', justifyContent: 'center', gap: 8, backgroundColor: CC.surface, borderWidth: 2, borderColor: CC.line, opacity: pressed ? 0.7 : 1 })}>
      <CAvatar name={p.name} h={p.hue} size={60} uri={(peer(p) as any).avatar} /><Text style={{ fontSize: vfs(20), fontWeight: '800', color: CC.ink, textAlign: 'center', alignSelf: 'stretch' }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{p.name}</Text>{p.label ? <Text style={{ fontSize: vfs(15), color: CC.inkSoft }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{p.label}</Text> : null}</Pressable>)}</Grid>
      : <CCard style={{ marginBottom: 14, gap: 10 }}><Text style={[ct.small, { fontSize: vfs(18), color: CC.ink }]}>{$t('app.chat.ElderMode.none_yet', 'Choose up to four people. Then one tap calls them.')}</Text><CBtn title={$t('app.chat.ElderMode.choose', 'Choose people')} onPress={() => navigation.navigate('ElderMode', { page: 'settings' })} /></CCard>}
    <View style={{ gap: 12 }}><CBtn kind="coral" icon="phone" title={`${$t('app.chat.ElderMode.emergency', 'Emergency')}: ${no}`} onPress={() => ring(no)} /><CBtn kind="ghost" title={$t('app.chat.ElderMode.go_back', 'Go back')} onPress={() => navigation.goBack()} /></View></CScreen>;
}

type Pic = { id: string; convId: string; url: string; from: string; at: number };
function Photos({ navigation }: any) {
  const shown = useShown(); const [items, setItems] = useState<Pic[] | null>(null); const [err, setErr] = useState<string | null>(null); const load = () => { setErr(null); return call<{ items: Pic[] }>('GET', '/me/elder/photos').then(r => setItems(r.items)).catch(e => setErr(e.message)); };
  useEffect(() => { void load(); }, []); const list = items ?? [];
  return <CScreen onRefresh={load} bottom={40}><CHeader title={$t('app.chat.ElderMode.photos', 'Photos')} sub={$t('app.chat.ElderMode.photos_sub', 'From your chats')} />
    {err ? <><Text style={[ct.small, { fontSize: vfs(17), color: CC.ink }]} accessibilityLiveRegion="polite">{err}</Text><CBtn kind="ghost" title={$t('app.chat.ElderMode.again', 'Try again')} onPress={load} /></> : !items ? <Text style={[ct.small, { fontSize: vfs(17), color: CC.ink }]}>{$t('app.chat.ElderMode.loading', 'Loading…')}</Text> : !list.some(p => shown(p.convId)) ? <Text style={[ct.small, { fontSize: vfs(18), color: CC.ink }]}>{$t('app.chat.ElderMode.no_photos', 'Photos people send you appear here.')}</Text> : null}
    <Grid>{list.filter(p => shown(p.convId)).map(p => <Pressable key={p.id} accessibilityRole="button" accessibilityLabel={`${$t('app.chat.ElderMode.photo', 'Photo')}. ${p.from || $t('app.chat.ElderMode.you', 'You')}. ${when(p.at)}`} onPress={() => navigation.navigate('ChatRoom', { id: p.convId })} style={{ width: '48%' }}>
      <Image source={{ uri: showUrl(p.url) ?? undefined }} style={{ width: '100%', aspectRatio: 1, borderRadius: 20, backgroundColor: CC.tealSoft }} /><Text style={{ fontSize: vfs(16), fontWeight: '700', color: CC.ink, marginTop: 6, alignSelf: 'stretch' }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{p.from || $t('app.chat.ElderMode.you', 'You')}</Text><Text style={ct.small}>{when(p.at)}</Text></Pressable>)}</Grid></CScreen>;
}

function Help({ navigation }: any) {
  const no = useElder(s => s.d?.emergency ?? '112'); const raji = useSwitch('rji');
  const full = () => { useElder.setState({ full: true }); navigation.popToTop?.(); };
  return <CScreen bottom={40}><CHeader title={$t('app.chat.ElderMode.help', 'Help')} /><View style={{ gap: 14 }}>
    <CBtn kind="coral" icon="phone" title={`${$t('app.chat.ElderMode.emergency', 'Emergency')}: ${no}`} onPress={() => ring(no)} />
    {raji ? <CBtn icon="mic" title={$t('app.chat.ElderMode.ask_raji', 'Ask RAJI')} onPress={() => navigation.navigate('RjiAi')} /> : null}
    <CBtn kind="ghost" title={$t('app.chat.ElderMode.help_pages', 'Help pages')} onPress={() => navigation.navigate('ContentHub')} />
    <CBtn kind="ghost" title={$t('app.chat.ElderMode.my_settings', 'Elder Mode settings')} onPress={() => navigation.navigate('ElderMode', { page: 'settings' })} />
    <CBtn kind="ghost" title={$t('app.chat.ElderMode.full', 'Open the full app')} onPress={full} /></View>
    <Text style={[ct.small, { marginTop: 12 }]}>{$t('app.chat.ElderMode.full_why', 'The big buttons come back the next time you open LoopVib.')}</Text></CScreen>;
}

function Settings({ navigation }: any) {
  useBack(); const d = useElder(s => s.d); const convs = useChat(s => s.convs), shown = useShown(); const shield = useSwitch('familyShield') && !!navigation.getState?.()?.routeNames?.includes(SHIELD); const { toast, show } = useCToast();
  const [on, setOn] = useState(false), [big, setBig] = useState(true), [aloud, setAloud] = useState(true); const [people, setPeople] = useState<{ id: string; name: string; label: string }[]>([]); const [pick, setPick] = useState(false), [busy, setBusy] = useState(false); const had = useRef(false);
  useEffect(() => { if (!d) { loadElder().catch(e => show(e.message, true)); return; } if (had.current) return; had.current = true; setOn(d.on); setBig(d.big); setAloud(d.aloud); setPeople(d.people.map(p => ({ id: p.id, name: p.name, label: p.label }))); }, [d]);
  const save = async () => { setBusy(true); try { const was = d; await saveElder({ on, big, aloud, people: people.map(p => ({ id: p.id, label: p.label.trim() })) }); useElder.setState({ full: false });
    show($t('app.chat.ElderMode.saved', 'Saved')); const a = a11yPrefs();
    if (on && big && a.text !== 'xl') await setA11y({ ...a, text: 'xl' }); else if (was?.on && was.big && (!on || !big) && a.text === 'xl') await setA11y({ ...a, text: 'm' });   // the app's own text size; it opens again once
    else if (on) navigation.popToTop?.(); } catch (e: any) { show(e.message, true); } finally { setBusy(false); } };
  const can = convs.filter(c => shown(c.id) && !c.group && !c.request && !(c as any).self && c.members?.[0] && !people.some(p => p.id === c.members[0].id));
  return <CScreen><CHeader title={$t('app.chat.ElderMode.title', 'Elder Mode')} sub={$t('app.chat.ElderMode.sub', 'Change it back at any time')} />
    <CCard style={{ marginBottom: 12 }}><CToggleRow label={$t('app.chat.ElderMode.title', 'Elder Mode')} value={on} onChange={setOn} /><Text style={ct.small}>{$t('app.chat.ElderMode.what', 'Four big buttons when you open LoopVib: Call, Messages, Photos and Help. Nothing is deleted.')}</Text>
      <CToggleRow label={$t('app.chat.ElderMode.big', 'Extra large words')} value={big} onChange={setBig} /><CToggleRow label={$t('app.chat.ElderMode.aloud', 'Read messages aloud')} value={aloud} onChange={setAloud} /><Text style={ct.small}>{$t('app.chat.ElderMode.aloud_why', 'A new message is read out while its chat is open.')}</Text></CCard>
    <CCard style={{ marginBottom: 12, gap: 8 }}><Text style={ct.h3}>{$t('app.chat.ElderMode.four', 'Four people on the call page')}</Text>
      {people.map(p => <FieldRow key={p.id}><View style={{ flex: 1 }}><CInput label={p.name} value={p.label} maxLength={20} placeholder={$t('app.chat.ElderMode.who_is', 'Daughter, son, doctor')} onChangeText={x => setPeople(people.map(y => y.id === p.id ? { ...y, label: x } : y))} /></View><CBtn small kind="ghost" title={$t('app.chat.ElderMode.remove', 'Remove')} onPress={() => setPeople(people.filter(y => y.id !== p.id))} /></FieldRow>)}
      {people.length < 4 ? <CBtn small kind="ghost" icon="plus" title={$t('app.chat.ElderMode.add', 'Add a person')} onPress={() => setPick(!pick)} /> : null}
      {pick && people.length < 4 ? can.length ? can.slice(0, 40).map(c => { const m = c.members[0]; return <CRow key={c.id} lead={<CAvatar name={m.name} h={m.hue ?? 180} size={40} uri={m.avatar} />} title={m.name} sub={m.handle} onPress={() => { setPeople([...people, { id: m.id, name: m.name, label: '' }]); setPick(false); }} />; }) : <PartEnd part="convs" none={<Text style={ct.small}>{$t('app.chat.ElderMode.no_one', 'Start a chat with somebody first.')}</Text>} /> : null}</CCard>
    {shield ? <CCard style={{ marginBottom: 12 }}><CRow icon="shield" title={$t('app.chat.ElderMode.shield', 'Scam Shield')} sub={$t('app.chat.ElderMode.shield_sub', 'Choose somebody you trust')} onPress={() => navigation.navigate(SHIELD)} /></CCard> : null}
    <CBtn title={$t('app.chat.ElderMode.save', 'Save')} disabled={busy || !d} onPress={save} />{toast}</CScreen>;
}

export function ElderMode(p: any) {
  const page = p.route?.params?.page ?? 'settings';
  return page === 'call' ? <HushLock><Call {...p} /></HushLock> : page === 'messages' ? <HushLock><ChatListSimple navigation={p.navigation} pushed /></HushLock> : page === 'photos' ? <HushLock><Photos {...p} /></HushLock> : page === 'help' ? <Help {...p} /> : <Settings {...p} />;
}

/** In an open chat: a new message from somebody else is read out. What was there when the chat opened is not. */
export function useElderVoice(id: string, quiet: boolean) {
  const on = useSwitch('elderMode'); const d = useElder(s => s.d); const msgs = useChat(s => s.msgs[id]); const last = useRef<string | null | undefined>(undefined);
  useEffect(() => { if (!msgs) return; const newest = msgs[msgs.length - 1]?.id ?? null; if (last.current === undefined) { last.current = newest; return; }
    const r = toRead(msgs as any, last.current); if (r || newest !== last.current) last.current = newest; if (r && on && d?.on && d.aloud && !quiet) Speech.speak(r.words, { rate: 0.85 }); }, [msgs, on, d, quiet]);
}

/** The one-time offer (the admin allows it; only with the person's own birth date of 60 or more). */
export function ElderOffer({ navigation }: any) {
  const on = useSwitch('elderMode'); const d = useElder(s => s.d); if (!on || !d?.offer) return null;
  return <CCard style={{ marginBottom: 12, gap: 10 }}><Text style={ct.h3}>{$t('app.chat.ElderMode.offer', 'Want bigger buttons?')}</Text><Text style={ct.small}>{$t('app.chat.ElderMode.what', 'Four big buttons when you open LoopVib: Call, Messages, Photos and Help. Nothing is deleted.')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}><CBtn small title={$t('app.chat.ElderMode.look', 'Have a look')} onPress={() => navigation.navigate('ElderMode', { page: 'settings' })} /><CBtn small kind="ghost" title={$t('app.chat.ElderMode.no_thanks', 'No, thank you')} onPress={() => saveElder({ later: true }).catch(() => {})} /></View></CCard>;
}
