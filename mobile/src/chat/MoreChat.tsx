// Owner 16 Dec ("OK all", the 16 parts page): four more chat parts, each behind its own switch (OFF) and each person's own off. Server: more_chat.py; plain rules: lib/moreParts.ts.
import { inkOn } from '../lib/contrast';
import { useOneSound } from '../lib/oneSound';
import { vfs, vsp } from '../theme/tokens';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';
import { useAudioPlayer, useAudioPlayerStatus } from 'expo-audio';
import { create } from 'zustand';
import { MoModal } from '../lib/motion';
import { confirm } from '../lib/dialog';
import { t as $t, useSwitch } from '../lib/config';
import { call, online } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { openLinkSafely } from '../lib/linkSafety';
import { clipSource } from '../lib/showUrl';
import { mediaKindOf } from '../lib/mediaFile';
import { outOfStep, sizeText, songAt, sumSize, type Listen } from '../lib/moreParts';
import { onEvent } from '../lib/realtime';
import { absUrl, useMediaViewer } from './media';
import { ChatIcon } from './ChatIcon';
import { CC } from './theme';
import { chat, type Conv } from './useChat';
import { CBtn, CCard, CChip, CHeader, CIconBtn, CInput, CRow, CScreen, CSegmented, CToggle, ct, useCToast, when } from './ui';

type Show = (m: string, err?: boolean) => void;
const Off = ({ title }: { title: string }) => <CScreen><CHeader title={title} /><Text style={ct.small}>{$t('app.chat.MoreChat.off', 'This isn’t available right now.')}</Text></CScreen>;

// ---- photos, files and links from all chats ----
type Item = { id: string; convId: string; chat: string; at: number; from: string; caption: string; links?: string[]; attachment?: { url: string; name?: string; size?: number; mime?: string; kind?: string; durationSec?: number } };
export function AllFilesRow({ navigation }: any) { const on = useSwitch('allChatFiles'); return on ? <CCard style={{ marginBottom: 12 }}><CRow icon="folder" title={$t('app.chat.MoreChat.all_files', 'Photos, files and links')} sub={$t('app.chat.MoreChat.all_files_sub', 'From all your chats, in one place')} onPress={() => navigation.navigate('AllFiles')} /></CCard> : null; }
type Kind = 'media' | 'files' | 'links';
export function AllFiles({ navigation }: any) {
  const on = useSwitch('allChatFiles'); const { toast, show } = useCToast(); const { open, viewer } = useMediaViewer(); const turn = useRef(0);
  const [kind, setKind] = useState<Kind>('media'); const [sort, setSort] = useState<'new' | 'big'>('new'); const [q, setQ] = useState(''); const [items, setItems] = useState<Item[] | null>(null); const [next, setNext] = useState<number | null>(null);
  const [pick, setPick] = useState<string[] | null>(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null); const title = $t('app.chat.MoreChat.all_files', 'Photos, files and links');
  const load = useCallback((off = 0) => { if (!on || !online()) return; const n = ++turn.current, me = scope(); setErr(null); if (!off) setItems(null);
    call<{ items: Item[]; next: number | null }>('GET', `/me/files/all?kind=${kind}&sort=${sort}&q=${encodeURIComponent(q.trim())}&off=${off}`).then(r => { if (n !== turn.current || !same(me)) return; setItems(x => (off && x ? [...x, ...r.items.filter(i => !x.some(y => y.id === i.id))] : r.items)); setNext(r.next); })
      .catch(e => { if (n === turn.current && same(me)) setErr(e.message); }); }, [on, kind, sort, q]);
  useEffect(() => { const t = setTimeout(() => load(), q ? 350 : 0); return () => clearTimeout(t); }, [load]); useEffect(() => setPick(null), [kind]);
  if (!on) return <Off title={title} />;
  const tap = (x: Item) => setPick(p => (p ? (p.includes(x.id) ? p.filter(i => i !== x.id) : [...p, x.id].slice(0, 100)) : p));
  const show1 = (x: Item) => { const a = x.attachment; if (pick) return tap(x); if (x.links) return openLinkSafely(x.links[0]); if (!a) return; const mk = mediaKindOf(a.url, a.mime);
    if (mk === 'image' || mk === 'video') open({ uri: absUrl(a.url), kind: mk, caption: [x.chat, x.caption].filter(Boolean).join(' · ') }); else openLinkSafely(absUrl(a.url)); };
  const drop = async () => { if (!pick?.length || busy || !(await confirm({ title: $t('app.chat.MoreChat.delete_ask', 'Delete {n} for you?').replace('{n}', String(pick.length)), message: $t('app.chat.MoreChat.delete_why', 'They go from your chats on all your phones. The other people in the chat still have them.'), ok: $t('app.chat.MoreChat.delete', 'Delete') }))) return;
    setBusy(true); call<{ deleted: number }>('POST', '/me/files/all/delete', { ids: pick }).then(r => { show($t('app.chat.MoreChat.deleted', '{n} deleted for you').replace('{n}', String(r.deleted))); setPick(null); load(); chat.refreshConvs(); }).catch(e => show(e.message, true)).finally(() => setBusy(false)); };
  const grid = kind === 'media';
  return <View style={{ flex: 1 }}><CScreen onNearEnd={() => { if (next !== null) load(next); }}>
    <CHeader title={title} sub={$t('app.chat.MoreChat.all_files_sub', 'From all your chats, in one place')} />
    <CSegmented value={kind} onChange={setKind} options={[{ key: 'media', label: $t('app.chat.MoreChat.photos', 'Photos') }, { key: 'files', label: $t('app.chat.MoreChat.files', 'Files') }, { key: 'links', label: $t('app.chat.MoreChat.links', 'Links') }]} style={{ marginBottom: 10 }} />
    <CInput value={q} onChangeText={setQ} maxLength={80} placeholder={$t('app.chat.MoreChat.find', 'Find by name, word or chat')} accessibilityLabel={$t('app.chat.MoreChat.find', 'Find by name, word or chat')} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 12 }}>
      {kind === 'links' ? null : <><CChip label={$t('app.chat.MoreChat.newest', 'Newest')} active={sort === 'new'} onPress={() => setSort('new')} /><CChip label={$t('app.chat.MoreChat.biggest', 'Biggest first')} active={sort === 'big'} onPress={() => setSort('big')} /></>}
      <CChip icon="check" label={pick ? $t('app.chat.MoreChat.done', 'Done') : $t('app.chat.MoreChat.choose', 'Choose')} active={!!pick} onPress={() => setPick(pick ? null : [])} /></View>
    {err ? <CCard><Text style={ct.small} accessibilityLiveRegion="polite">{err}</Text><CBtn small kind="ghost" title={$t('app.chat.MoreChat.again', 'Try again')} onPress={() => load()} /></CCard> : null}
    {!items && !err ? <Text style={ct.small} accessibilityLiveRegion="polite">{$t('app.chat.MoreChat.loading', 'Loading…')}</Text> : null}
    {grid ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 4 }}>{items?.map(x => { const a = x.attachment!, vid = mediaKindOf(a.url, a.mime) === 'video', got = pick?.includes(x.id);
      return <Pressable key={x.id} onPress={() => show1(x)} onLongPress={() => setPick(p => p ?? [x.id])} accessibilityRole={pick ? 'checkbox' : 'imagebutton'} accessibilityState={pick ? { checked: !!got } : undefined} accessibilityLabel={`${vid ? $t('app.chat.MoreChat.a_video', 'Video') : $t('app.chat.MoreChat.a_photo', 'Photo')}, ${x.chat}, ${when(x.at)}`}
        style={{ width: '32.5%', aspectRatio: 1, borderRadius: 10, overflow: 'hidden', backgroundColor: CC.tealSoft }}>
        {vid ? <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: '#1A1D2B' }}><ChatIcon name="video" size={26} color="#fff" /></View> : <Image source={{ uri: absUrl(a.url) }} style={{ width: '100%', height: '100%' }} resizeMode="cover" />}
        {a.size ? <Text style={{ position: 'absolute', left: 5, bottom: 5, color: '#fff', backgroundColor: 'rgba(0,0,0,.62)', borderRadius: 7, overflow: 'hidden', paddingHorizontal: vsp(6), paddingVertical: vsp(1), fontSize: vfs(11), fontWeight: '700' }}>{sizeText(a.size)}</Text> : null}
        {pick ? <View style={{ position: 'absolute', right: 5, top: 5, width: 24, height: 24, borderRadius: 12, borderWidth: 2, borderColor: '#fff', backgroundColor: got ? CC.teal : 'rgba(0,0,0,.35)', alignItems: 'center', justifyContent: 'center' }}>{got ? <ChatIcon name="check" size={14} color={inkOn(CC.teal)} /> : null}</View> : null}</Pressable>; })}</View>
      : items?.length ? <CCard>{items.map(x => <CRow key={x.id} icon={kind === 'links' ? 'link' : 'folder'} title={(x.links?.[0] ?? x.attachment?.name ?? $t('app.chat.MoreChat.a_file', 'File')).replace(/^https?:\/\//, '')} sub={[x.chat, sizeText(x.attachment?.size), when(x.at)].filter(Boolean).join(' · ')}
        right={pick ? <CToggle value={pick.includes(x.id)} onChange={() => tap(x)} label={$t('app.chat.MoreChat.choose', 'Choose')} /> : undefined} onPress={() => show1(x)} />)}</CCard> : null}
    {items && !items.length && !err ? <Text style={[ct.small, { marginTop: 10 }]}>{q ? $t('app.chat.MoreChat.nothing_found', 'Nothing found.') : $t('app.chat.MoreChat.nothing', 'Nothing here yet.')}</Text> : null}
    <Text style={[ct.small, { marginTop: 16 }]}>{$t('app.chat.MoreChat.not_here', 'Locked chats, photos that open once and end-to-end encrypted messages are not shown here.')}</Text>
  </CScreen>
    {pick?.length ? <View style={{ padding: vsp(14), backgroundColor: CC.surface, borderTopWidth: 1, borderColor: CC.line, flexDirection: 'row', alignItems: 'center', gap: 10 }}><Text style={[ct.h3, { flex: 1 }]} accessibilityLiveRegion="polite">{[String(pick.length), sizeText(sumSize(items ?? [], pick))].filter(Boolean).join(' · ')}</Text>
      <CBtn small icon="trash" title={$t('app.chat.MoreChat.delete_for_me', 'Delete for me')} disabled={busy} onPress={drop} /></View> : null}
    {viewer}{toast}</View>;
}

// ---- keep this chat private ----
export const keptPrivate = (c: Conv | null | undefined): boolean => !!(c as any)?.privateMode;
export function PrivateRow({ c, show }: { c: Conv; show: Show }) {
  const on = useSwitch('privateChatMode'); const v = (c as any).privateMode as { mine: boolean } | undefined; const [busy, setBusy] = useState(false);
  if ((!on && !v) || c.request || (c as any).self) return null;
  const put = (want: boolean) => { if (busy) return; setBusy(true); call('PUT', `/conv/${c.id}/private`, { on: want }).then(() => chat.refreshConvs()).then(() => show(want ? $t('app.chat.MoreChat.private_on', 'This chat is kept private') : $t('app.chat.MoreChat.private_off', 'Turned off'))).catch((e: any) => show(e.message, true)).finally(() => setBusy(false)); };
  return <CRow icon="shield" title={$t('app.chat.MoreChat.private', 'Keep this chat private')} sub={$t('app.chat.MoreChat.private_sub', 'No saving, forwarding or PDF from LoopVib, and RAJI stays out. Everyone here sees that it is on.')} right={<CToggle value={!!v} onChange={put} label={$t('app.chat.MoreChat.private', 'Keep this chat private')} />} />;
}
/** Secret chat (backend/app/secret_chat.py, lib/secretKeep.ts): keeping it private, and words leave our server once the other phone has them. */
export function SecretRow({ c, show }: { c: Conv; show: Show }) {
  const on = useSwitch('secretChat'); const v = c.secretMode; const [busy, setBusy] = useState(false); const name = $t('app.chat.MoreChat.secret', 'Secret chat');
  if ((!on && !v) || c.group || c.request || (c as any).self) return null;
  const put = async (want: boolean) => {
    if (busy || (want && !(await confirm({ title: $t('app.chat.MoreChat.secret_ask', 'Start a secret chat?'), message: $t('app.chat.MoreChat.secret_what', 'New texts leave our server once the other phone has them. After that they are only on your two phones: a new phone or a browser won’t have them, and each phone keeps the newest 200. Photos and voice notes stay on the server until you delete them. RAJI stays out, and nothing can be forwarded or saved from LoopVib.'), ok: $t('app.chat.MoreChat.secret_start', 'Start') })))) return;
    setBusy(true); call('PUT', `/conv/${c.id}/secret`, { on: want }).then(() => chat.refreshConvs()).then(() => show(want ? $t('app.chat.MoreChat.secret_on', 'Secret chat is on') : $t('app.chat.MoreChat.secret_off', 'Secret chat is off. New messages are kept as in every chat.'))).catch((e: any) => show(e.message, true)).finally(() => setBusy(false)); };
  return <CRow icon="lock" title={name} sub={$t('app.chat.MoreChat.secret_sub', 'Texts leave our server once the other phone has them. You both see that it is on.')} right={<CToggle value={!!v} onChange={x => { void put(x); }} label={name} />} />;
}
export function PrivateNote({ c }: { c: Conv }) {
  if (!keptPrivate(c)) return null;
  return <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, backgroundColor: CC.tealSoft, borderRadius: 14, paddingHorizontal: vsp(12), paddingVertical: vsp(9), marginBottom: 10 }}><ChatIcon name="shield" size={17} color={CC.teal} />
    <Text style={[ct.small, { flex: 1, color: CC.ink }]}>{c.secretMode ? `${$t('app.chat.MoreChat.secret_note', 'Secret chat: texts are only on your two phones once they have arrived.')} ` : ''}{$t('app.chat.MoreChat.private_note', 'This chat is kept private. LoopVib can’t stop someone from taking a photo of the screen.')}</Text></View>;
}

// ---- a key for first messages ----
export function MessageKeyCard({ show }: { show: Show }) {
  const on = useSwitch('firstMsgKey'); const [code, setCode] = useState<string | null | undefined>(undefined); const [busy, setBusy] = useState(false);
  useEffect(() => { if (!on || !online()) return; let live = true; const me = scope(); call<{ code: string | null }>('GET', '/me/message-key').then(r => { if (live && same(me)) setCode(r.code); }).catch(() => {}); return () => { live = false; }; }, [on]);
  if (!on || code === undefined) return null;
  const act = (m: 'PUT' | 'DELETE', said: string) => { if (busy) return; setBusy(true); call<{ code: string | null }>(m, '/me/message-key').then(r => { setCode(r.code); show(said); }).catch((e: any) => show(e.message, true)).finally(() => setBusy(false)); };
  return <CCard style={{ marginBottom: 12 }}>
    <CRow icon="key" title={$t('app.chat.MoreChat.key', 'Key for first messages')} sub={$t('app.chat.MoreChat.key_sub', 'A stranger needs your 4 digits before a first message. Friends and people you follow never need them.')} right={<CToggle value={!!code} onChange={x => act(x ? 'PUT' : 'DELETE', x ? $t('app.chat.MoreChat.key_on', 'Your key is ready') : $t('app.chat.MoreChat.key_off', 'Nobody needs a key now'))} label={$t('app.chat.MoreChat.key', 'Key for first messages')} />} />
    {code ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12, marginTop: 6 }}><Text accessibilityLabel={code.split('').join(' ')} style={{ fontSize: vfs(30), letterSpacing: 8, fontWeight: '700', color: CC.ink, flex: 1 }}>{code}</Text>
      <CBtn small kind="ghost" title={$t('app.chat.MoreChat.new_key', 'New key')} disabled={busy} onPress={() => act('PUT', $t('app.chat.MoreChat.new_key_done', 'New key. People you already talk to stay.'))} /></View> : null}
    {code ? <Text style={ct.small}>{$t('app.chat.MoreChat.key_tell', 'Give it with your @ID to people you want to hear from. After a few wrong keys a person has to wait a day.')}</Text> : null}</CCard>;
}
/** Asked from anywhere a chat is started (useChat.newConv): the first message waits until the key is right, or the person closes it. */
export const useKeyAsk = create<{ uid: string | null; done: ((ok: boolean) => void) | null }>(() => ({ uid: null, done: null }));
export const askForKey = (uid: string): Promise<boolean> => new Promise(done => { useKeyAsk.getState().done?.(false); useKeyAsk.setState({ uid, done }); });
export function KeyHost() {
  const { uid, done } = useKeyAsk(); const [v, setV] = useState(''); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false); useEffect(() => { setV(''); setErr(''); }, [uid]);
  if (!uid) return null;
  const end = (ok: boolean) => { useKeyAsk.setState({ uid: null, done: null }); done?.(ok); };
  const go = () => { if (busy || v.length !== 4) return; setBusy(true); setErr(''); call('POST', `/people/${encodeURIComponent(uid)}/message-key`, { code: v }).then(() => end(true)).catch((e: any) => { setErr(e.message); setV(''); }).finally(() => setBusy(false)); };
  return <MoModal transparent animationType="fade" visible onRequestClose={() => end(false)}><View style={{ flex: 1, backgroundColor: 'rgba(8,10,20,.6)', justifyContent: 'center', padding: vsp(22) }}>
    <CCard style={{ width: '100%', maxWidth: 420, alignSelf: 'center' }}><Text style={ct.h3} accessibilityRole="header">{$t('app.chat.MoreChat.ask_key', 'This person asks for a key')}</Text>
      <Text style={[ct.small, { marginVertical: 8 }]}>{$t('app.chat.MoreChat.ask_key_sub', 'Type the 4 digits they gave you. You need them only once.')}</Text>
      <CInput value={v} onChangeText={t => setV(t.replace(/\D/g, '').slice(0, 4))} keyboardType="number-pad" autoFocus maxLength={4} onSubmitEditing={go} accessibilityLabel={$t('app.chat.MoreChat.four_digits', '4 digits')} placeholder="0000" style={{ textAlign: 'center', fontSize: vfs(26), letterSpacing: 10 }} />
      {err ? <Text style={[ct.small, { color: CC.coral, marginBottom: 8 }]} accessibilityLiveRegion="polite">{err}</Text> : null}
      <CBtn title={$t('app.chat.MoreChat.go_on', 'Go on')} disabled={busy || v.length !== 4} onPress={go} /><CBtn kind="ghost" title={$t('app.chat.MoreChat.close', 'Close')} onPress={() => end(false)} style={{ marginTop: 8 }} /></CCard></View></MoModal>;
}

// ---- hear a song together ----
type Song = { id: string; title: string; artist?: string | null; durationSec?: number; coverUrl?: string | null };
function Sound({ url, v, skew, onOver }: { url: string; v: Listen; skew: number; onOver: () => void }) {
  const p = useAudioPlayer(clipSource(absUrl(url))); const st = useAudioPlayerStatus(p); const over = useRef(false); useOneSound(p);   // one sound app-wide, stops behind other screens
  useEffect(() => { over.current = false; }, [url]);
  useEffect(() => { try { if (!v.playing) { p.pause(); return; } const t = songAt(v, Date.now(), skew); if (outOfStep(p.currentTime || 0, t)) p.seekTo(t); p.play(); } catch {} }, [p, v, skew, st.isLoaded]);
  useEffect(() => { if (st.didJustFinish && !over.current) { over.current = true; onOver(); } }, [st.didJustFinish]);
  return null;
}
/** In the chat, above the messages. It sounds only on phones whose person tapped Join, and only while this chat is open. */
export function ListenBar({ c, show }: { c: Conv; show: Show }) {
  const on = useSwitch('listenTogether'); const [v, setV] = useState<Listen | null>(null); const [skew, setSkew] = useState(0); const [hear, setHear] = useState(false); const [more, setMore] = useState(false); const heard = useRef(false); heard.current = hear;
  const took = (r: Listen) => { setV(r); setSkew(r.now - Date.now()); if (!r.on) setHear(false); };
  const load = useCallback(() => { if (on && online() && !c.request) call<Listen>('GET', `/conv/${c.id}/listen`).then(took).catch(() => {}); }, [on, c.id, c.request]);
  useEffect(() => { setV(null); setHear(false); load(); const a = onEvent('listen.changed', (e: any) => { if (e.convId === c.id) load(); }); const t = setInterval(() => { if (heard.current) load(); }, 15_000);
    return () => { a(); clearInterval(t); if (heard.current) call('POST', `/conv/${c.id}/listen`, { do: 'leave' }).catch(() => {}); }; }, [load]);
  if (!on || !v?.on) return null;
  const act = (what: string, more2: object = {}) => call<Listen>('POST', `/conv/${c.id}/listen`, { do: what, ...more2 }).then(r => { took(r); return r; }).catch((e: any) => show(e.message, true));
  const now = v.items?.[v.i ?? 0]; const names = (v.people ?? []).map(p => p.name.split(' ')[0]).join(', ');
  return <CCard style={{ marginBottom: 10 }}>
    {hear && now?.url ? <Sound url={now.url} v={v} skew={skew} onOver={() => act('next', { song: v.i })} /> : null}
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
      {now?.coverUrl ? <Image source={{ uri: absUrl(now.coverUrl) }} style={{ width: 46, height: 46, borderRadius: 12 }} /> : <View style={{ width: 46, height: 46, borderRadius: 12, backgroundColor: CC.tealSoft, alignItems: 'center', justifyContent: 'center' }}><ChatIcon name="speaker" size={22} color={CC.teal} /></View>}
      <Pressable style={{ flex: 1, minHeight: 44, justifyContent: 'center' }} onPress={() => setMore(!more)} accessibilityRole="button" accessibilityState={{ expanded: more }}><Text style={ct.h3} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{now?.title ?? $t('app.chat.MoreChat.song_gone', 'This song is no longer here')}</Text>
        <Text style={ct.small} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{names ? $t('app.chat.MoreChat.listening', '{names} listening').replace('{names}', names) : $t('app.chat.MoreChat.together', 'Listen together')}</Text></Pressable>
      {hear ? <><CIconBtn size={44} name={v.playing ? 'pause' : 'play'} label={v.playing ? $t('app.chat.MoreChat.pause', 'Pause for everyone') : $t('app.chat.MoreChat.play', 'Play for everyone')} onPress={() => act(v.playing ? 'pause' : 'play')} /><CIconBtn size={44} name="forward" label={$t('app.chat.MoreChat.next', 'Next song')} onPress={() => act('next', { song: v.i })} /></>
        : <CBtn small title={$t('app.chat.MoreChat.join', 'Join')} onPress={() => act('join').then(r => { if (r) setHear(true); })} />}</View>
    {more ? <View style={{ marginTop: 8 }}>{v.items?.map((x, n) => <CRow key={`${x.id}${n}`} icon={n === v.i ? 'play' : 'speaker'} title={x.title ?? $t('app.chat.MoreChat.song_gone', 'This song is no longer here')} sub={x.artist ?? undefined} right={x.by && n !== v.i ? <CIconBtn size={44} name="close" label={$t('app.chat.MoreChat.take_out', 'Take this song out')} onPress={() => act('remove', { song: n })} /> : undefined} />)}
      <SongPick onPick={s => act('add', { sound: s.id })} />
      {hear ? <CBtn small kind="ghost" title={$t('app.chat.MoreChat.leave', 'Stop listening')} onPress={() => act('leave').then(() => setHear(false))} /> : null}</View> : null}</CCard>;
}
function SongPick({ onPick }: { onPick: (s: Song) => void }) {
  const [q, setQ] = useState(''); const [hits, setHits] = useState<Song[] | null>(null); const [err, setErr] = useState('');
  useEffect(() => { let live = true; const t = setTimeout(() => { setErr(''); call<{ items: Song[] }>('GET', `/sounds${q.trim() ? `?q=${encodeURIComponent(q.trim())}` : ''}`).then(r => { if (live) setHits(r.items.slice(0, 8)); }).catch(e => { if (live) setErr(e.message); }); }, 300); return () => { live = false; clearTimeout(t); }; }, [q]);
  return <View><CInput value={q} onChangeText={setQ} maxLength={60} placeholder={$t('app.chat.MoreChat.find_song', 'Find a song in LoopVib sounds')} accessibilityLabel={$t('app.chat.MoreChat.find_song', 'Find a song in LoopVib sounds')} />
    {err ? <Text style={ct.small}>{err}</Text> : null}{hits?.map(s => <CRow key={s.id} icon="plus" title={s.title} sub={s.artist ?? undefined} onPress={() => onPick(s)} />)}
    {hits && !hits.length ? <Text style={ct.small}>{$t('app.chat.MoreChat.nothing_found', 'Nothing found.')}</Text> : null}</View>;
}
/** In the Share sheet of a chat: the first song starts it. The bar above takes over. */
export function ListenStart({ c, onClose, show }: { c: Conv; onClose: () => void; show: Show }) {
  return <View><Text style={ct.h3} accessibilityRole="header">{$t('app.chat.MoreChat.together', 'Listen together')}</Text><Text style={[ct.small, { marginVertical: 6 }]}>{$t('app.chat.MoreChat.together_sub', 'Pick a song. Everyone in this chat who joins hears it at the same time.')}</Text>
    <SongPick onPick={s => call('POST', `/conv/${c.id}/listen`, { do: 'add', sound: s.id }).then(onClose).catch((e: any) => show(e.message, true))} /><CBtn small kind="ghost" title={$t('app.chat.MoreChat.close', 'Close')} onPress={onClose} /></View>;
}
