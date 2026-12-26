// Owner 16 Dec (yes to the features page): small additions to Hush, each behind its own switch (OFF). Servers: chat_story_extras.py, photo_paper_extras.py.
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { Image, Pressable, ScrollView, Text, View } from 'react-native';
import { MoModal } from '../lib/motion';
import { PAGE_COL } from '../lib/sheetRoom';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { t as $t, useLimit, useSwitch } from '../lib/config';
import { call } from '../lib/api';
import { pickMany, type PickedMedia } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import { showUrl } from '../lib/showUrl';
import { CC } from './theme';
import { CBtn, CCard, CChip, CInput, CSegmented, CToggleRow, ct } from './ui';
import { ChatIcon } from './ChatIcon';
import { VoicePlayer } from './VoiceNote';

type Older = 'new' | '25' | '100' | 'all';
/** groupHistory: how much a person who joins may read. Admins choose; everybody can see what is chosen. */
export function HistoryCard({ id, admin }: { id: string; admin: boolean }) {
  const on = useSwitch('groupHistory'); const [v, setV] = useState<Older | null>(null); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { if (on) call<{ messages: Older }>('GET', `/conv/${id}/history`).then(r => setV(r.messages)).catch(e => setErr(e.message)); }, [on, id]);
  if (!on || (!v && !err)) return null;
  const opts: { key: Older; label: string }[] = [{ key: 'new', label: $t("app.chat.PaperAndMore.older_none", "None") }, { key: '25', label: $t("app.chat.PaperAndMore.older_25", "Last 25") }, { key: '100', label: $t("app.chat.PaperAndMore.older_100", "Last 100") }, { key: 'all', label: $t("app.chat.PaperAndMore.older_all", "All") }];
  return <CCard style={{ marginBottom: 10 }}><Text style={ct.h3}>{$t("app.chat.PaperAndMore.older", "Older messages for new members")}</Text>
    <Text style={[ct.small, { marginBottom: 8 }]}>{$t("app.chat.PaperAndMore.older_why", "How many messages from before they joined a new member can read. The group is told when this changes.")}</Text>
    {admin && v ? <CSegmented value={v} options={opts} onChange={k => { const was = v; setV(k); call<{ messages: Older }>('PUT', `/conv/${id}/history`, { messages: k }).then(r => { setV(r.messages); setErr(null); }).catch(e => { setV(was); setErr(e.message); }); }} /> : v ? <Text style={[ct.small, { color: CC.ink, fontWeight: '700' }]}>{opts.find(o => o.key === v)?.label}</Text> : null}
    {err ? <Text style={ct.small} accessibilityLiveRegion="polite">{err}</Text> : null}</CCard>;
}

/** voiceOnce: chosen while the voice message is being recorded. */
export function PlayOnceRow({ value, onChange }: { value: boolean; onChange: (v: boolean) => void }) {
  return <View style={{ marginBottom: 6 }}><CToggleRow value={value} onChange={onChange} label={$t("app.chat.PaperAndMore.play_once", "Play only once")} />
    <Text style={ct.small}>{$t("app.chat.PaperAndMore.play_once_why", "They can listen one time. It can't be saved or forwarded.")}</Text></View>;
}
/** The page that plays it: it is spent when this opens, so it says so and waits for the tap on play. */
export function PlayOnce({ uri, sec, onClose }: { uri: string; sec?: number; onClose: () => void }) {
  return <View style={{ flex: 1, backgroundColor: '#0A0C18', alignItems: 'center', justifyContent: 'center', gap: 18, padding: vsp(28) }}>
    <View style={{ width: 84, height: 84, borderRadius: 42, backgroundColor: 'rgba(255,255,255,.12)', alignItems: 'center', justifyContent: 'center' }}><ChatIcon name="mic" size={34} color="#fff" /></View>
    <Text style={{ color: '#fff', fontSize: vfs(20), fontWeight: '700' }} accessibilityRole="header">{$t("app.chat.PaperAndMore.plays_once", "This message plays once")}</Text>
    <Text style={{ color: 'rgba(255,255,255,.75)', textAlign: 'center' }}>{$t("app.chat.PaperAndMore.plays_once_why", "When you close this page, it is gone.")}</Text>
    <View style={{ backgroundColor: 'rgba(255,255,255,.12)', borderRadius: 18, padding: vsp(14) }}><VoicePlayer uri={uri} me durationSec={sec} /></View>
    <CBtn title={$t("app.chat.PaperAndMore.done", "Done")} onPress={onClose} /></View>;
}

type Page = { photo: string; url: string; view: string; found: boolean; look: Look }; type Look = 'bw' | 'colour' | 'photo';
const said = (e: any) => String(e?.message ?? e);
/** paperScan: photos of a paper, straightened on our server, then sent as one PDF. Nothing is sent before the last button. */
export function PaperScan({ open, onClose, onSend }: { open: boolean; onClose: () => void; onSend: (f: { url: string; name: string; mime: string; size: number }) => Promise<any> }) {
  const ins = useSafeAreaInsets(); const most = useLimit('paperScanPages', 20); const [pages, setPages] = useState<Page[]>([]); const [look, setLook] = useState<Look>('bw'); const [name, setName] = useState(''); const [busy, setBusy] = useState(''); const [err, setErr] = useState('');
  useEffect(() => { if (open) { setPages([]); setName(''); setErr(''); setBusy(''); } }, [open]);
  const scan = (photo: string, l: Look) => call<{ url: string; view: string; found: boolean }>('POST', '/paper/page', { url: photo, look: l }).then(r => ({ ...r, photo, look: l }));
  const job = async (what: string, f: () => Promise<void>) => { if (busy) return; setBusy(what); setErr(''); try { await f(); } catch (e) { setErr(said(e)); } finally { setBusy(''); } };
  const add = (from: 'camera' | 'gallery') => job($t("app.chat.PaperAndMore.straightening", "Straightening the page…"), async () => { const got = await pickMany(from, { allow: 'images', max: Math.max(1, most - pages.length), original: true });
    for (const f of got) { const up = await uploadMedia(f.uri, f.mime, f.name); const p = await scan(up.url, look); setPages(x => [...x, p]); } });
  const change = (l: Look) => job($t("app.chat.PaperAndMore.changing", "Changing the pages…"), async () => { setLook(l); const out: Page[] = []; for (const p of pages) out.push(p.look === l ? p : await scan(p.photo, l)); setPages(out); });
  const send = () => job($t("app.chat.PaperAndMore.making", "Making the PDF…"), async () => { const f = await call<any>('POST', '/paper/pdf', { pages: pages.map(p => p.url), photos: pages.map(p => p.photo), name: name.trim() }); await onSend(f); onClose(); });
  return <MoModal typed visible={open} animationType="slide" onRequestClose={busy ? () => {} : onClose} statusBarTranslucent><View style={{ flex: 1, backgroundColor: CC.bg, paddingTop: ins.top + 8 }}>
    <View style={{ ...PAGE_COL, flexDirection: 'row', alignItems: 'center', paddingHorizontal: vsp(16), gap: 10 }}><Text style={[ct.h1, { flex: 1 }]} accessibilityRole="header">{$t("app.chat.PaperAndMore.scan", "Scan a paper")}</Text>
      <Pressable onPress={onClose} disabled={!!busy} accessibilityRole="button" accessibilityLabel={$t("app.chat.PaperAndMore.close", "Close")} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}><ChatIcon name="close" size={22} color={CC.ink} /></Pressable></View>
    <ScrollView contentContainerStyle={{ ...PAGE_COL, padding: vsp(16), paddingBottom: ins.bottom + 30, gap: 12 }} keyboardShouldPersistTaps="handled">
      {!pages.length ? <CCard><Text style={ct.h3}>{$t("app.chat.PaperAndMore.scan_how", "Put the paper on a dark table and take a photo of all of it.")}</Text><Text style={[ct.small, { marginTop: 6 }]}>{$t("app.chat.PaperAndMore.scan_what", "We straighten it, clean it and make one PDF. You see every page before anything is sent.")}</Text></CCard> : <>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10 }}>{pages.map((p, i) => <View key={p.url} style={{ width: '47%' }}>
          <Image source={{ uri: showUrl(p.view) ?? undefined }} resizeMode="contain" accessibilityLabel={`${$t("app.chat.PaperAndMore.page", "Page")} ${i + 1}`} style={{ width: '100%', aspectRatio: 0.72, borderRadius: 12, backgroundColor: '#fff', borderWidth: 1, borderColor: CC.line }} />
          <View style={{ flexDirection: 'row', alignItems: 'center' }}><Text style={[ct.small, { flex: 1 }]}>{$t("app.chat.PaperAndMore.page", "Page")} {i + 1}</Text>
            <Pressable onPress={() => setPages(x => x.filter(y => y !== p))} disabled={!!busy} accessibilityRole="button" accessibilityLabel={`${$t("app.chat.PaperAndMore.remove_page", "Remove page")} ${i + 1}`} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}><ChatIcon name="trash" size={18} color={CC.coral} /></Pressable></View>
          {p.found ? null : <Text style={ct.small}>{$t("app.chat.PaperAndMore.no_edges", "We couldn't see the edges, so this is the whole photo.")}</Text>}</View>)}</View>
        <CSegmented value={look} onChange={change} options={[{ key: 'bw', label: $t("app.chat.PaperAndMore.bw", "Black and white") }, { key: 'colour', label: $t("app.chat.PaperAndMore.colour", "Colour") }, { key: 'photo', label: $t("app.chat.PaperAndMore.photo", "Photo") }]} />
        <CInput label={$t("app.chat.PaperAndMore.file_name", "File name")} value={name} onChangeText={setName} maxLength={60} placeholder={$t("app.chat.PaperAndMore.file_name_eg", "Receipt")} /></>}
      {pages.length < most ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}><CChip icon="camera" label={pages.length ? $t("app.chat.PaperAndMore.next_page", "Next page") : $t("app.chat.PaperAndMore.take", "Take a photo")} onPress={busy ? undefined : () => add('camera')} /><CChip icon="folder" label={$t("app.chat.PaperAndMore.choose", "Choose photos")} onPress={busy ? undefined : () => add('gallery')} /></View>
        : <Text style={ct.small}>{$t("app.chat.PaperAndMore.full", "That is the most pages for one PDF.")}</Text>}
      {busy || err ? <Text style={[ct.small, err ? { color: CC.coral, fontWeight: '700' } : null]} accessibilityLiveRegion="polite">{busy || err}</Text> : null}
      {pages.length ? <CBtn title={`${$t("app.chat.PaperAndMore.send_pdf", "Send as PDF")} (${pages.length})`} icon="send" disabled={!!busy} onPress={send} /> : null}
    </ScrollView></View></MoModal>;
}

/** movingPhotos: asked once, before a photo that has a film goes out. Closing sends nothing. */
export function MovingAsk({ file, onDone }: { file: PickedMedia | null; onDone: (f: PickedMedia | null) => void }) {
  const [on, setOn] = useState(true); const [sound, setSound] = useState(false); useEffect(() => { setOn(true); setSound(false); }, [file?.uri]);
  return <MoModal visible={!!file} transparent animationType="slide" onRequestClose={() => onDone(null)}><View style={{ flex: 1, justifyContent: 'flex-end', backgroundColor: 'rgba(0,0,0,.45)' }}>
    <View accessibilityViewIsModal style={{ backgroundColor: CC.bg, borderTopLeftRadius: 26, borderTopRightRadius: 26, padding: vsp(18), gap: 10 }}>
      <Text style={ct.h3} accessibilityRole="header">{$t("app.chat.PaperAndMore.this_moves", "This photo can move")}</Text>
      {file ? <Image source={{ uri: file.uri }} style={{ width: '100%', height: 220, borderRadius: 16 }} resizeMode="cover" /> : null}
      <CToggleRow value={on} onChange={setOn} label={$t("app.chat.PaperAndMore.moving", "Moving photo")} />
      {on ? <CToggleRow value={sound} onChange={setSound} label={$t("app.chat.PaperAndMore.with_sound", "With sound")} /> : null}
      <CBtn title={$t("app.chat.PaperAndMore.use", "Continue")} onPress={() => file && onDone({ ...file, moving: on ? (sound ? 'sound' : 'on') : undefined })} />
      <CBtn kind="ghost" title={$t("app.chat.PaperAndMore.cancel", "Cancel")} onPress={() => onDone(null)} /></View></View></MoModal>;
}
