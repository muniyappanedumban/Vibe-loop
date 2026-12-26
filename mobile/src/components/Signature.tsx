import { inkOn } from '../lib/contrast';
import { useOneSound } from '../lib/oneSound';
import { linkInk } from '../lib/linkInk';
import { vfs, vsp } from '../theme/tokens';
import { Lx } from '../lib/lexicon';
// LoopVib signature features, each behind an admin switch (features.feedDial / moodRing / echoes):
//  • Streamdial — the user tunes their own For You (Friends to Discover, Calm to Hype).
//  • Mood Ring — a person's live Mood colours the ring around their avatar everywhere.
//  • Echo — 10-second voice reactions on a Drop.
import { onSpark } from '../theme/skylineTheme';
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { onLeave } from '../lib/accountScope';
import { View, Text, Pressable, Platform } from 'react-native';
import { create } from 'zustand';
import { C, S, T, R } from '../theme/tokens';
import { Icon } from './Icon';
import { Avatar } from './UI';
import { call, online } from '../lib/api';
import { useFeature, useConfig } from '../lib/config';
import { vibeEchoOn } from '../lib/vibeModules';
import { uploadMedia } from '../lib/uploads';
import { useVoiceRecorder, VoicePlayer } from '../chat/VoiceNote';
import { useAudioPlayer, useAudioPlayerStatus } from 'expo-audio';
import { ago } from '../lib/util';
import { absUrl } from '../chat/media';
import { clipSource } from '../lib/showUrl';
import { useNavigation } from '@react-navigation/native';

// ---------- Streamdial ----------
const STEPS = [0, 0.25, 0.5, 0.75, 1];
function Dial({ left, right, value, onChange }: { left: string; right: string; value: number; onChange: (v: number) => void }) {
  return (
    <View style={{ marginTop: S.md }}>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', marginBottom: 8 }}><Text style={T.small}>{left}</Text><Text style={T.small}>{right}</Text></View>
      <View style={{ flexDirection: 'row', alignItems: 'center', height: 28 }}>
        <View style={{ position: 'absolute', left: 12, right: 12, height: 4, borderRadius: 2, backgroundColor: C.line }} />
        {STEPS.map(v => (
          <Pressable key={v} onPress={() => onChange(v)} hitSlop={8} accessibilityRole="adjustable" accessibilityLabel={`${left} to ${right}: ${Math.round(v * 100)}%`} style={{ flex: 1, alignItems: 'center' }}>
            <View style={{ width: v === value ? 24 : 12, height: v === value ? 24 : 12, borderRadius: 12, backgroundColor: v <= value ? C.violet : C.surface, borderWidth: 2, borderColor: v <= value ? C.violet : C.line }} />
          </Pressable>))}
      </View>
    </View>
  );
}
export function FeedDial({ onChanged }: { onChanged: () => void }) {
  const [err, setErr] = useState(''); const saved = React.useRef<any>(null);   // what the server has: a refused change goes back to it
  const on = useFeature('feedDial'); const [open, setOpen] = useState(false); const [d, setD] = useState<{ friends: number; hype: number; boosts?: boolean } | null>(null);
  useEffect(() => { if (on && open && !d && online()) call<any>('GET', '/me/feed-dial').then(r => { saved.current = r; setD(r); }).catch(() => {}); }, [open]);
  if (!on || !online()) return null;
  const save = (next: { friends: number; hype: number; boosts?: boolean }) => { setD(next); setErr(''); call('PUT', '/me/feed-dial', next).then(() => { saved.current = next; onChanged(); }).catch(e => { setD(x => (x === next ? saved.current : x)); setErr(e?.message ?? 'Not saved. Please try again.'); }); };
  return (
    <View style={{ marginTop: S.sm }}>
      <Pressable onPress={() => setOpen(!open)} accessibilityRole="button" style={{ flexDirection: 'row', alignItems: 'center', gap: 6, alignSelf: 'flex-start', minHeight: 44 }}>
        <Icon name="wand" size={16} color={C.violet} /><Text style={{ color: linkInk(), fontWeight: '700' }}><Lx s={$t("app.components.Signature.streamdial", "Streamdial")} /></Text><Text style={[T.small, { flexShrink: 1 }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{$t("app.components.Signature.choose_what_you_see", "· choose what you see")}</Text>
      </Pressable>
      {open && d ? <View style={{ backgroundColor: C.surface, borderRadius: R.lg, padding: S.lg, marginTop: S.sm, borderWidth: 1, borderColor: C.line }}>
        {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{err}</Text> : null}
        <Dial left="Discover" right="Friends" value={d.friends} onChange={v => save({ ...d, friends: v })} />
        <Dial left="Calm" right="Hype" value={d.hype} onChange={v => save({ ...d, hype: v })} />
        <Pressable hitSlop={{ top: 13, bottom: 13, left: 12, right: 12 }} onPress={() => save({ ...d, boosts: d.boosts === false })} accessibilityRole="switch" accessibilityState={{ checked: d.boosts !== false }} aria-checked={d.boosts !== false} style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginTop: 10 }}>
          <Text style={{ fontWeight: '700', color: C.ink }}>{$t("app.components.Signature.show_boosted_posts", "Show boosted posts")}</Text><Text style={{ fontWeight: '700', color: d.boosts === false ? C.inkSoft : C.violet }}>{d.boosts === false ? 'Off' : 'On'}</Text>
        </Pressable>
        <Text style={[T.small, { marginTop: S.md }]}>{$t("app.components.Signature.changes_your_for_you_instantly_only_you_", "Changes your Mix instantly. Only you can see this.")}</Text>
      </View> : null}
    </View>
  );
}

// ---------- Mood Ring ----------
type Ring = { bg?: string | null; moji?: number | null; at: number };
export const useMoodRings = create<{ rings: Record<string, Ring>; at: number; load: () => void }>((set, get) => ({
  rings: {}, at: 0,
  load: () => { if (!online() || Date.now() - get().at < 60_000) return; set({ at: Date.now() }); call<Record<string, Ring>>('GET', '/moods/rings').then(rings => set({ rings })).catch(() => {}); },
}));
onLeave(() => useMoodRings.setState({ rings: {}, at: 0 }));
const MOJI_HUES = ['#5B4CF5', '#FF6B4A', '#0EA5A0', '#FFC23D', '#E5484D', '#2BD9A8', '#7C6CFF'];
export const ringColor = (r?: Ring) => (!r ? null : r.bg ?? MOJI_HUES[(r.moji ?? 0) % MOJI_HUES.length]);
/** Avatar with a Mood Ring when that person has a live Mood (and the admin switch is on). */
export function MoodAvatar({ userId, name, hue, size = 36, uri }: { userId?: string; name: string; hue?: number; size?: number; uri?: string | null }) {
  const on = useFeature('moodRing'); const ring = useMoodRings(s => (userId ? s.rings[userId] : undefined)); const load = useMoodRings(s => s.load);
  useEffect(() => { if (on) load(); }, [on]);
  const color = on ? ringColor(ring) : null;
  if (!color) return <Avatar name={name} hue={hue} size={size} uri={uri} />;
  return <View style={{ padding: vsp(2), borderRadius: size, borderWidth: 2.5, borderColor: color }} accessibilityRole="image" accessibilityLabel={`${name} has a live Mood`}><Avatar name={name} hue={hue} size={size - 9} uri={uri} /></View>;
}

// ---------- Echo ----------
export function EchoPanel({ postId, isAuthor, show }: { postId: string; isAuthor: boolean; show: (m: string, k?: 'ok' | 'err') => void }) {
  const on = useFeature('echoes'); const [items, setItems] = useState<any[]>([]); const [busy, setBusy] = useState(false);
  const chains = useConfig(s => vibeEchoOn(s.cfg.features)); const nav = useNavigation<any>();   // R167-09 (OFF): open an Echo's chain
  const load = () => call<any[]>('GET', `/posts/${postId}/echoes`).then(setItems).catch(() => {});
  useEffect(() => { if (on && online()) load(); }, [postId, on]);
  const rec = useVoiceRecorder(async f => {
    if (f.durationSec > 10) return show('Voice replies are up to 10 seconds', 'err');
    setBusy(true);
    try { const up = await uploadMedia(f.uri, 'audio/m4a', `echo-${Date.now()}.m4a`); await call('POST', `/posts/${postId}/echoes`, { url: up.url, durationSec: Math.max(1, f.durationSec) }); show('Echo posted'); load(); }
    catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  }, m => show(m, 'err'));
  if (!on || !online()) return null;
  return (
    <View style={{ backgroundColor: C.violetSoft, borderRadius: R.lg, padding: S.md, marginBottom: S.lg }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
        <Icon name="mic" size={18} color={C.violet} />
        <View style={{ flex: 1 }}><Text style={T.h3}>{$t("app.components.Signature.echoes", "Echoes ·")} {items.length}</Text><Text style={T.small}>10-second voice reactions</Text></View>
        {Platform.OS !== 'web' ? <Pressable onPressIn={rec.start} onPressOut={() => rec.stop(true)} disabled={busy} accessibilityRole="button" accessibilityLabel={$t("app.components.Signature.hold_to_record_an_echo", "Hold to record an Echo")}
          style={{ paddingHorizontal: vsp(14), minHeight: 44, borderRadius: 22, backgroundColor: rec.on ? C.danger : C.violet, alignItems: 'center', justifyContent: 'center' }}>
          <Text style={{ color: inkOn(rec.on ? C.danger : C.violet), fontWeight: '700' }}>{busy ? 'Posting…' : rec.on ? 'Release to post' : 'Hold to Echo'}</Text></Pressable> : <Text style={T.small}>{$t("app.components.Signature.record_in_the_app", "Record in the app")}</Text>}
      </View>
      {items.map(e => (
        <View key={e.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, marginTop: S.md }}>
          <MoodAvatar userId={e.user?.id} name={e.user?.name ?? '?'} hue={e.user?.hue} size={30} uri={e.user?.avatar} />
          <View style={{ flex: 1 }}><Text style={{ fontWeight: '700', fontSize: vfs(12), color: C.ink }} numberOfLines={1}>{e.user?.handle} <Text style={T.small}>{ago(e.at)}</Text></Text><VoicePlayer uri={absUrl(e.url)} me={false} durationSec={e.durationSec} /></View>
          {chains ? <Pressable accessibilityRole="button" onPress={() => nav.navigate('EchoChain', { id: e.id })} hitSlop={14} accessibilityLabel={$t("app.components.Signature.echo_chain", "Replies to this Echo")}><Icon name="chevron" size={16} color={C.inkSoft} /></Pressable> : null}
          {e.mine || isAuthor ? <Pressable accessibilityRole="button" onPress={() => call('DELETE', `/echoes/${e.id}`).then(load).catch(err => show(err.message, 'err'))} hitSlop={14} accessibilityLabel={$t("app.components.Signature.delete_echo", "Delete Echo")}><Icon name="close" size={16} color={C.inkSoft} /></Pressable> : null}
        </View>))}
    </View>
  );
}

// ---------- Canvas audio layer ----------
export function CanvasAudio({ url, title }: { url: string; title?: string }) {
  const player = useAudioPlayer(clipSource(absUrl(url))); const st = useAudioPlayerStatus(player); useOneSound(player);   // one sound app-wide, stops behind other screens
  const pct = st.duration ? Math.min(100, (st.currentTime / st.duration) * 100) : 0;
  return (
    <Pressable onPress={() => (st.playing ? player.pause() : (st.currentTime >= (st.duration || 0) - 0.1 && player.seekTo(0), player.play()))} accessibilityRole="button" accessibilityLabel={st.playing ? 'Pause Canvas audio' : 'Play Canvas audio'}
      style={{ flexDirection: 'row', alignItems: 'center', gap: 10, marginHorizontal: 12, marginTop: 10, padding: vsp(10), borderRadius: R.md, backgroundColor: C.night }}>
      <View style={{ width: 32, height: 32, borderRadius: 16, backgroundColor: C.lime, alignItems: 'center', justifyContent: 'center' }}><Icon name={st.playing ? 'pause' : 'play'} size={16} color={onSpark(C.ink)} /></View>
      <View style={{ flex: 1 }}>
        <Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(12) }} numberOfLines={1}>{title || 'Canvas audio'}</Text>
        <View style={{ height: 3, borderRadius: 2, backgroundColor: 'rgba(255,255,255,.2)', marginTop: 6 }}><View style={{ width: `${pct}%`, height: 3, borderRadius: 2, backgroundColor: C.lime }} /></View>
      </View>
      <Icon name="music" size={16} color="rgba(255,255,255,.7)" />
    </Pressable>
  );
}
