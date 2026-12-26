// Old Moods (owner's yes, 16 Dec; features.moodArchive, OFF): my own ended Moods, by month. Only I can open them, and the server asks that every time (mood_archive.py).
import { vfs, vsp } from '../../theme/tokens';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { ApiError, call, online } from '../../lib/api';
import { t as $t } from '../../lib/config';
import { inkOn } from '../../lib/contrast';
import { date } from '../../lib/locale';
import { byMonth } from '../../lib/moodView';
import { MoModal } from '../../lib/motion';
import { R, S } from '../../theme/tokens';
import { BubbleMoji } from '../BubbleMojiView';
import { ChatIcon } from '../ChatIcon';
import { absUrl, MoodThumb } from '../media';
import { CC } from '../theme';
import { CBtn, CCard, CHeader, CIconBtn, CScreen, ct, useCToast } from '../ui';
import { VideoClip } from '../../components/VideoClip';
import { VoicePlayer } from '../VoiceNote';
import { SignInNeeded } from './Chats';
import { RedBtn } from './Mood';

export type OldMood = { id: string; kind: string; text: string; moji: number | null; bg: string | null; at: number; media: { url: string; kind: string; mime?: string; durationSec?: number | null } | null };
type Page = { items: OldMood[]; next: string | null; waiting: number; on: boolean; kept: number; max: number; full: boolean };
const isVoice = (m: OldMood) => m.kind === 'voice'; const GAP = 8;
const short = (at: number) => date(at, { day: 'numeric', month: 'short' });
const kindName = (m: OldMood) => m.kind === 'photo' ? $t('app.chat.screens.OldMoods.photo', 'Photo') : m.kind === 'video' ? $t('app.chat.screens.OldMoods.video', 'Video') : isVoice(m) ? $t('app.chat.screens.OldMoods.voice', 'Voice') : m.text || $t('app.chat.screens.OldMoods.mood', 'Mood');

function Tile({ m, w, onPress }: { m: OldMood; w: number; onPress: () => void }) {
  const back = m.bg ?? CC.teal; const pic = !!m.media && !isVoice(m); const fg = pic ? '#FFFFFF' : inkOn(back);
  return <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={`${kindName(m)}, ${short(m.at)}`} style={({ pressed }) => ({ width: w, height: w * 4 / 3, borderRadius: 14, overflow: 'hidden', backgroundColor: back, opacity: pressed ? 0.8 : 1 })}>
    {pic ? <MoodThumb uri={m.media!.url} kind={m.media!.kind as 'image' | 'video'} /> : <View style={{ flex: 1, padding: vsp(9), paddingBottom: vsp(28), alignItems: isVoice(m) || m.moji ? 'center' : 'flex-start', justifyContent: isVoice(m) || m.moji ? 'center' : 'flex-start' }}>
      {isVoice(m) ? <ChatIcon name="mic" size={30} color={fg} fill="transparent" /> : m.kind === 'mood' && m.moji ? <BubbleMoji id={m.moji} size={54} /> : <Text numberOfLines={4} style={{ color: fg, fontWeight: '700', fontSize: vfs(14), lineHeight: 18 }}>{m.text}</Text>}</View>}
    <View style={{ position: 'absolute', left: 6, bottom: 6, borderRadius: 8, paddingHorizontal: vsp(6), paddingVertical: vsp(2), backgroundColor: pic ? 'rgba(0,0,0,.6)' : 'transparent' }}><Text maxFontSizeMultiplier={1.3} style={{ color: fg, fontSize: vfs(12), fontWeight: '700' }}>{short(m.at)}</Text></View>
  </Pressable>;
}

function One({ m, onClose, onGone }: { m: OldMood; onClose: () => void; onGone: (id: string) => void }) {
  const ins = useSafeAreaInsets(); const [x, setX] = useState<(OldMood & { views: number | null; reactions: number }) | null>(null); const [err, setErr] = useState<string | null>(null);
  const [ask, setAsk] = useState(false); const [busy, setBusy] = useState(false); const [failed, setFailed] = useState(false); const [h, setH] = useState(0); const sent = useRef(false);
  const load = useCallback(() => { setErr(null); call<any>('GET', `/me/moods/archive/${m.id}`).then(setX).catch(e => setErr(e?.message ?? '')); }, [m.id]); useEffect(load, [load]);
  const del = () => { if (sent.current) return; sent.current = true; setBusy(true); setFailed(false);
    call('DELETE', `/me/moods/archive/${m.id}`).then(() => onGone(m.id)).catch(e => { if (e instanceof ApiError && e.status === 404) onGone(m.id); else setFailed(true); }).finally(() => { sent.current = false; setBusy(false); }); };
  const media = x?.media; const words = !m.media; const back = words ? m.bg ?? CC.teal : '#0B1214';
  const saw = x?.views === 1 ? $t('app.chat.screens.OldMoods.one_saw', '1 person saw it') : `${x?.views} ${$t('app.chat.screens.OldMoods.saw', 'people saw it')}`;
  const line = !x ? '' : x.views == null ? `${x.reactions} ${$t('app.chat.screens.OldMoods.reacted', 'reacted')}` : `${saw}, ${x.reactions} ${$t('app.chat.screens.OldMoods.reacted', 'reacted')}`;
  return <View style={{ flex: 1, backgroundColor: CC.bg, paddingTop: ins.top + 8, paddingBottom: ins.bottom + 16, paddingHorizontal: vsp(16) }}><View style={{ flex: 1, gap: S.md, width: '100%', maxWidth: 720, alignSelf: 'center' }}>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}><CIconBtn size={44} name="back" label={$t('app.chat.screens.OldMoods.back', 'Back')} onPress={onClose} />
      <View style={{ flex: 1 }}><Text style={[ct.h3, { fontSize: vfs(18) }]} accessibilityRole="header">{date(m.at, { day: 'numeric', month: 'long', year: 'numeric' })}</Text><Text style={ct.small}>{$t('app.chat.screens.OldMoods.only_you', 'Only you can see this')}</Text></View></View>
    <View onLayout={e => setH(e.nativeEvent.layout.height)} style={{ flex: 1, minHeight: 200, borderRadius: R.lg, overflow: 'hidden', backgroundColor: back, alignItems: 'center', justifyContent: 'center' }}>
      {words ? m.kind === 'mood' && m.moji ? <BubbleMoji id={m.moji} size={170} /> : <Text style={{ color: inkOn(back), fontWeight: '700', fontSize: vfs(28), textAlign: 'center', padding: vsp(24) }}>{m.text}</Text>
        : err ? null : !media ? <Text style={{ color: '#D5DDE0' }}>{$t('app.chat.screens.OldMoods.loading', 'Loading…')}</Text>
        : isVoice(m) ? <View style={{ width: '88%', padding: vsp(20), borderRadius: R.lg, backgroundColor: 'rgba(255,255,255,.12)' }}><VoicePlayer uri={absUrl(media.url)} me durationSec={media.durationSec ?? undefined} /></View>
        : media.kind === 'video' ? h ? <VideoClip uri={absUrl(media.url)} h={h} fit="contain" sound seek ctlTop={12} player={{ hush: true, style: { top: 12 } }} active={!ask} onError={() => setErr('')} /> : null
        : <Image source={{ uri: absUrl(media.url) }} onError={() => setErr('')} resizeMode="contain" accessibilityLabel={m.text || kindName(m)} style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, width: '100%', height: '100%' }} />}
      {err != null ? <View accessibilityRole="alert" style={{ position: 'absolute', left: 16, right: 16, bottom: 16 + ins.bottom, gap: S.sm, alignItems: 'center', padding: vsp(14), borderRadius: R.lg, backgroundColor: CC.surface }}><Text style={{ color: CC.ink, fontWeight: '600', textAlign: 'center' }}>{err || $t('app.chat.screens.OldMoods.not_loaded', 'This didn’t load. Check your connection.')}</Text><CBtn small kind="ghost" title={$t('app.chat.screens.OldMoods.again', 'Try again')} onPress={load} /></View> : null}
    </View>
    {m.media && m.text ? <Text style={{ color: CC.ink, fontSize: vfs(17), lineHeight: 23, fontWeight: '600' }}>{m.text}</Text> : null}
    {ask ? <CCard style={{ gap: S.sm }}><Text style={[ct.h3, { fontSize: vfs(18) }]} accessibilityRole="header">{failed ? $t('app.chat.screens.OldMoods.not_deleted', 'It wasn’t deleted') : $t('app.chat.screens.OldMoods.ask', 'Delete this Mood?')}</Text>
        <Text style={ct.small}>{failed ? $t('app.chat.screens.OldMoods.check', 'Check your connection and try again.') : m.media ? $t('app.chat.screens.OldMoods.ask_file', 'It is removed from our server with its file. You can’t get it back.') : $t('app.chat.screens.OldMoods.ask_words', 'It is removed from our server. You can’t get it back.')}</Text>
        <RedBtn icon="trash" disabled={busy} title={busy ? $t('app.chat.screens.OldMoods.deleting', 'Deleting…') : $t('app.chat.screens.OldMoods.delete', 'Delete')} onPress={del} /><CBtn kind="ghost" disabled={busy} title={$t('app.chat.screens.OldMoods.keep', 'Keep it')} onPress={() => { setAsk(false); setFailed(false); }} /></CCard>
      : <>{line ? <Text style={ct.small}>{line}</Text> : null}<RedBtn icon="trash" title={$t('app.chat.screens.OldMoods.delete', 'Delete')} onPress={() => setAsk(true)} /></>}
  </View></View>;
}

export function OldMoods({ navigation }: any) {
  const [d, setD] = useState<Page | null>(null); const [err, setErr] = useState<{ text: string; off: boolean } | null>(null); const [w, setW] = useState(0); const [open, setOpen] = useState<OldMood | null>(null); const [more, setMore] = useState(false);
  const { toast, show } = useCToast();
  const load = useCallback(async () => { if (!online()) return; setErr(null); try { setD(await call<Page>('GET', '/me/moods/archive')); } catch (e: any) { setErr({ text: e?.message ?? '', off: e instanceof ApiError && e.status === 404 }); } }, []);
  useEffect(() => { load(); return navigation.addListener?.('focus', load); }, [load]);
  const next = () => { if (!d?.next || more) return; setMore(true); call<Page>('GET', `/me/moods/archive?before=${encodeURIComponent(d.next)}`).then(p => setD(x => ({ ...p, waiting: x?.waiting ?? 0, items: [...(x?.items ?? []), ...p.items.filter(i => !x?.items.some(y => y.id === i.id))] }))).catch(e => show(e.message, true)).finally(() => setMore(false)); };
  if (!online()) return <SignInNeeded navigation={navigation} />;
  const tile = w ? Math.floor((w - GAP * 2) / 3) : 0;
  const settings = () => navigation.navigate('MoodSettings');
  return <View style={{ flex: 1 }}><CScreen onRefresh={load}>
    <CHeader title={$t('app.chat.screens.OldMoods.title', 'Old Moods')} sub={$t('app.chat.screens.OldMoods.sub', 'Only you can see these')} right={<CIconBtn name="gear" label={$t('app.chat.screens.Mood.mood_settings', 'Mood settings')} onPress={settings} />} />
    <View onLayout={e => setW(e.nativeEvent.layout.width)} />
    {err && !d ? <CCard style={{ gap: S.sm }}><Text style={ct.small}>{err.off ? $t('app.chat.screens.OldMoods.off', 'Old Moods can’t be opened right now. Yours are not deleted. You can delete them in Mood settings.') : $t('app.chat.screens.OldMoods.not_loaded', 'This didn’t load. Check your connection.')}</Text>
        <CBtn small kind="ghost" title={err.off ? $t('app.chat.screens.Mood.mood_settings', 'Mood settings') : $t('app.chat.screens.OldMoods.again', 'Try again')} onPress={err.off ? settings : load} /></CCard>
      : !d ? <Text style={ct.small}>{$t('app.chat.screens.OldMoods.loading', 'Loading…')}</Text> : <>
      {d.full ? <CCard style={{ marginBottom: S.md }}><Text style={[ct.h3, { fontSize: vfs(16) }]}>{$t('app.chat.screens.OldMoods.full', 'Your old Moods are full')}</Text><Text style={ct.small}>{$t('app.chat.screens.OldMoods.full_sub', 'New Moods are not kept until you delete some old ones.')}</Text></CCard> : null}
      {!d.items.length ? <View style={{ minHeight: 380, alignItems: 'center', justifyContent: 'center', gap: S.sm, paddingHorizontal: vsp(24) }}>
          <View style={{ width: 76, height: 76, borderRadius: 38, alignItems: 'center', justifyContent: 'center', backgroundColor: CC.tealSoft }}><ChatIcon name="lock" size={32} color={CC.ink} fill="transparent" /></View>
          <Text style={[ct.h3, { fontSize: vfs(19), textAlign: 'center' }]} accessibilityRole="header">{$t('app.chat.screens.OldMoods.none', 'No old Moods yet')}</Text>
          <Text style={[ct.small, { textAlign: 'center', marginBottom: S.sm }]}>{d.on ? $t('app.chat.screens.OldMoods.none_on', 'Your next Mood comes here when it ends for everyone else.') : $t('app.chat.screens.OldMoods.none_off', 'Turn on “Keep my old Moods” first. Moods that are already gone can’t come back.')}</Text>
          <CBtn title={d.on ? $t('app.chat.screens.OldMoods.share', 'Share a Mood') : $t('app.chat.screens.Mood.mood_settings', 'Mood settings')} onPress={() => (d.on ? navigation.navigate('StatusCompose') : settings())} /></View>
        : byMonth(d.items).map(g => <View key={g.month} style={{ marginBottom: S.lg }}><Text style={[ct.small, { fontWeight: '700', marginBottom: S.sm }]} accessibilityRole="header">{g.month}</Text>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: GAP }}>{tile ? g.items.map(m => <Tile key={m.id} m={m} w={tile} onPress={() => setOpen(m)} />) : null}</View></View>)}
      {d.next ? <CBtn kind="ghost" disabled={more} title={more ? $t('app.chat.screens.OldMoods.loading', 'Loading…') : $t('app.chat.screens.OldMoods.older', 'Show older')} onPress={next} /> : null}</>}
  </CScreen>
  <MoModal visible={!!open} animationType="slide" onRequestClose={() => setOpen(null)} statusBarTranslucent>{open ? <One m={open} onClose={() => setOpen(null)} onGone={id => { setOpen(null); setD(x => x && { ...x, kept: x.kept - 1, full: false, items: x.items.filter(i => i.id !== id) }); show($t('app.chat.screens.OldMoods.deleted', 'Mood deleted')); }} /> : null}</MoModal>
  {toast}</View>;
}
