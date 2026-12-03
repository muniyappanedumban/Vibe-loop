import { TownJoin } from '../TownJoin';
import { t as $t } from '../../lib/config';
import { usePulled } from '../../lib/usePulled';
import { useConfig } from '../../lib/config';
import { publicGroupsOn, LABEL_HOOD } from '../../lib/publicGroups';
import { R, S } from '../../theme/tokens';
import { Fx, useMotion } from '../../lib/motion';
import { useVoiceRecorder, VoicePlayer } from '../VoiceNote';
import React, { useEffect, useState } from 'react';
import { HushSponsoredRow } from '../../components/Sponsored';
import { View, Text, Pressable, ScrollView, StyleSheet, Share } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import QRCode from 'react-native-qrcode-svg';
import { CC, AQUA } from '../theme';
import { ChatIcon } from '../ChatIcon';
import { BubbleMoji } from '../BubbleMojiView';
import { BUBBLEMOJI, BUBBLE_CATEGORIES, CHAT_REACTIONS } from '../bubblemoji';
import { CScreen, CTop, CHeader, CIconBtn, CAvatar, CCard, CBtn, CChip, CRow, CInput, CToggle, CNotReady, useCToast, ct, when, hue } from '../ui';
import { useChat, chat, Status, Town } from '../useChat';
import { dmWith, mayGoPlain } from '../sealGate';
import { useSession, online, call } from '../../lib/api';
import { useT, useFeature, useLimit } from '../../lib/config';
import { useOutbox } from '../../lib/outbox';
import { profileLink } from '../../lib/links';
import { OfflineNote } from '../OfflineNote';
import { PickedMedia, MoodThumb, MoodVideo, absUrl } from '../media';
import { MediaTray } from '../../components/MediaTray';
import { useMediaTray } from '../../lib/media';
import { Image, Platform } from 'react-native';
import { SignInNeeded } from './Chats';

export function Friends({ navigation }: any) {
  const st = useChat(); const tr = useT(); const [h, setH] = useState(''); const { toast, show } = useCToast();
  const moReq = useMotion('hush.friend_request'); const moAccept = useMotion('hush.accept'); const moSquad = useMotion('hush.squad_list');
  const [sentN, setSentN] = useState(0); const [acceptN, setAcceptN] = useState(0);
  if (!online()) return <SignInNeeded navigation={navigation} />;
  const run = (p: Promise<any>, ok: string) => p.then(() => show(ok)).catch(e => show(e.message, true));
  const besties = st.friends.filter(f => f.bestie);
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CTop title={tr('nav.Friends', 'Squad')} right={<CIconBtn name="qr" label={$t("app.chat.screens.People.my_code", "My code")} onPress={() => navigation.navigate('MyCode')} />} />
      <View style={{ flexDirection: 'row', gap: S.sm }}><View style={{ flex: 1 }}><CInput placeholder={$t("app.chat.screens.People.add_by_exact_id", "Add by exact @ID")} value={h} onChangeText={t => setH(t.trim().toLowerCase())} autoCapitalize="none" /></View>
        <Fx on={moReq} kind="pop" changesOnly trigger={sentN}><CBtn title={$t("app.chat.screens.People.add", "Add")} icon="plus" onPress={() => { const v = h.trim().replace(/^@+/, ''); if (v.length < 2) { run(Promise.reject(new Error('Type their @ID first')), ''); return; } chat.friendRequest('@' + v).then(() => { show('Friend request sent'); setH(''); setSentN(n => n + 1); }).catch(e => show(e.message, true)); }} /></Fx></View>
      {besties.length ? (<><Text style={[ct.tiny, { marginBottom: S.sm }]}>{$t("app.chat.screens.People.besties", "BESTIES")}</Text>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.md }} style={{ marginBottom: 14 }}>
          {besties.map(f => <Pressable accessibilityRole="button" key={f.id} onPress={() => chat.newConv([f.id]).then(c => navigation.navigate('ChatRoom', { id: c.id }))} style={{ alignItems: 'center', width: 64 }}><CAvatar name={f.name} h={f.hue} size={54} ring online /><Text style={[ct.small, { marginTop: S.xs }]} numberOfLines={1}>{f.name.split(' ')[0]}</Text></Pressable>)}
        </ScrollView></>) : null}
      {st.incoming.length ? (<><Text style={[ct.tiny, { marginBottom: S.sm }]}>{$t("app.chat.screens.People.requests", "REQUESTS ·")} {st.incoming.length}</Text>
        {st.incoming.map(r => (
          <CCard key={r.id} style={{ marginBottom: S.sm, flexDirection: 'row', alignItems: 'center', gap: 10 }}>
            <CAvatar name={r.from.name} h={r.from.hue} /><View style={{ flex: 1 }}><Text style={ct.h3}>{r.from.name}</Text><Text style={ct.small}>{r.from.handle} · {when(r.at)}</Text></View>
            <CBtn small title={$t("app.chat.screens.People.accept", "Accept")} onPress={() => chat.answer(r.id, true).then(() => { show(`You and ${r.from.name} are friends`); setAcceptN(n => n + 1); }).catch(e => show(e.message, true))} />
            <CIconBtn name="close" label={$t("app.chat.screens.People.decline", "Decline")} onPress={() => run(chat.answer(r.id, false), 'Declined')} />
          </CCard>))}</>) : null}
      {st.outgoing.length ? <Text style={[ct.small, { marginVertical: 6 }]}>{$t("app.chat.screens.People.waiting_on", "Waiting on:")} {st.outgoing.map(o => o.to.handle).join(', ')}</Text> : null}
      <Fx on={moAccept} kind="pop" changesOnly trigger={acceptN}><Text style={[ct.tiny, { marginVertical: S.sm }]}>{$t("app.chat.screens.People.all_friends", "ALL FRIENDS ·")} {st.friends.length}</Text></Fx>
      <Fx on={moSquad} kind="rise" changesOnly trigger={st.friends.length}>{st.friends.map(f => (
        <CCard key={f.id} style={{ marginBottom: S.sm, padding: 10 }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
            <CAvatar name={f.name} h={f.hue} size={46} uri={f.avatar} online={!!f.lastSeen && Date.now() - f.lastSeen < 120_000} />
            <View style={{ flex: 1 }}><Text style={ct.h3}>{f.name}{f.flame ? ` · streak ${f.flame}d` : ''} {f.close ? '· Inner Circle' : ''}</Text><Text style={ct.small} numberOfLines={1}>{f.moodDrop?.text ? `Mood: ${f.moodDrop.text} · ` : ''}{f.handle}{f.bio ? ` · ${f.bio}` : ''}</Text></View>
            <Pressable accessibilityRole="button" onPress={() => run(chat.ping(f.id, 64, 'wave'), `Waved at ${f.name.split(' ')[0]}`)} accessibilityLabel={`Wave at ${f.name}`} style={s.mini}><ChatIcon name="wave" size={18} color={CC.teal} /></Pressable>
            <Pressable accessibilityRole="button" onPress={() => run(chat.ping(f.id, 17, 'heart'), 'Heart Ping sent')} accessibilityLabel={`Heart ping ${f.name}`} style={s.mini}><ChatIcon name="heart" size={18} color={CC.coral} /></Pressable>
            <Pressable accessibilityRole="button" onPress={() => chat.newConv([f.id]).then(c => navigation.navigate('ChatRoom', { id: c.id })).catch(e => show(e.message, true))} accessibilityLabel={`Message ${f.name}`} style={s.mini}><ChatIcon name="chats" size={18} color={CC.ink} /></Pressable>
          </View>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: S.sm }}>
            <CChip label={$t("app.chat.screens.People.inner_circle", "Inner Circle")} icon="shield" active={!!f.close} onPress={() => run(chat.friendFlag(f.id, { close: !f.close }), f.close ? 'Removed from Inner Circle' : 'Added to Inner Circle')} />
            <CChip label={$t("app.chat.screens.People.bestie", "Bestie")} icon="star" active={!!f.bestie} onPress={() => run(chat.friendFlag(f.id, { bestie: !f.bestie }), 'Updated')} />
            <CChip label={$t("app.chat.screens.People.thanks", "Thanks")} icon="heart" onPress={() => run(chat.ping(f.id, 233, 'thanks' as any), 'Thank You Tap sent')} />
            <CChip label={$t("app.chat.screens.People.celebrate", "Celebrate")} icon="spark" onPress={() => run(chat.ping(f.id, 42, 'celebrate' as any), 'Celebrate Tap sent')} />
          </View>
        </CCard>))}</Fx>
      {!st.friends.length ? <Text style={ct.small}>{$t("app.chat.screens.People.no_friends_yet_add_someone_by_id", "No friends yet — add someone by @ID.")}</Text> : null}
    </CScreen>{toast}</View>
  );
}

export function MyCode() {
  const sess = useSession(); const me = sess.accounts.find(a => a.id === sess.activeId); const handle = me?.handle ?? '@you'; const link = profileLink(handle);
  return (
    <CScreen>
      <CHeader title={$t("app.chat.screens.People.id_card", "ID Card")} sub={$t("app.chat.screens.People.share_this_instead_of_a_phone_number", "Share this instead of a phone number")} />
      <LinearGradient colors={AQUA as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={s.card}>
        <CAvatar name={me?.name ?? 'You'} h={me?.hue ?? 180} size={64} />
        <Text style={{ color: '#fff', fontWeight: '700', fontSize: 22, marginTop: 10 }}>{me?.name}</Text>
        <Text style={{ color: 'rgba(255,255,255,.85)', fontWeight: '700' }}>{handle}</Text>
        <View style={s.qr}><QRCode value={link} size={180} color={CC.ink} backgroundColor="#fff" /></View>
        <Text style={{ color: '#fff', fontWeight: '700', marginTop: 10 }}>{link.replace('https://', '')}</Text>
      </LinearGradient>
      <CBtn title={$t("app.chat.screens.People.share_my_id_link", "Share my ID link")} icon="share" style={{ marginTop: S.lg }} onPress={() => Share.share({ message: `Find me on VibeLoop: ${link}` }).catch(() => {})} />
      <CNotReady what="ScanMe (scan a code)" why="Camera scanning isn't connected yet — use Find by exact @ID instead." />
    </CScreen>
  );
}

const BGS = ['#00B39B', '#14A8E6', '#FF6B5A', '#0B1F24', '#7B5CFF', '#FFC93C'];
export function Vibes({ navigation }: any) {
  const st = useChat(); const tr = useT(); const sess = useSession(); useOutbox(s => s.items); const netOn = useOutbox(s => s.online); const pend = chat.pendingStatuses(); const mediaOn = useFeature('moodMedia'); const statusH = useLimit('statusHours', 24);
  const moRing = useMotion('hush.moods_ring');
  if (!online()) return <SignInNeeded navigation={navigation} />;
  const mine = st.statuses.filter(x => typeof x.by === 'string' || (x.by as any).id === sess.activeId); const others = st.statuses.filter(x => !mine.includes(x));
  return (
    <CScreen>
      <CTop title={tr('nav.Vibes', 'Moods')} />
      <OfflineNote what="Moods" />
      <CCard onPress={() => navigation.navigate('StatusCompose')} style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, marginBottom: 14 }}>
        <LinearGradient colors={AQUA as any} style={{ width: 52, height: 52, borderRadius: 18, alignItems: 'center', justifyContent: 'center' }}><ChatIcon name="plus" color="#fff" /></LinearGradient>
        <View style={{ flex: 1 }}><Text style={ct.h3}>{mine.length ? `Your Vibe · ${mine.length} active` : 'Share a Mood'}</Text><Text style={ct.small}>{mediaOn ? 'Photo, video, text or mood' : 'Text or mood'} · disappears after {statusH} {$t("app.chat.screens.People.hours", "hours")}</Text></View>
      </CCard>
      <Text style={[ct.tiny, { marginBottom: S.sm }]}>{$t("app.chat.screens.People.recent", "RECENT ·")} {others.length}</Text>
      <Fx on={moRing} kind="rise" changesOnly trigger={others.length}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10 }}>
        {pend.map(v => <StatusTile key={v.id} v={v} />)}
        {[...mine, ...others].map(v => <StatusTile key={v.id} v={v} onPress={() => navigation.navigate('StatusView', { id: v.id })} />)}
      </View></Fx>
      {st.statuses.length ? <HushSponsoredRow place="hush_moods" /> : null}
      {!st.statuses.length ? <Text style={ct.small}>{netOn ? 'No Moods from your Squad right now.' : 'Moods from your Squad load when you’re back online.'}</Text> : null}
    </CScreen>
  );
}
function StatusTile({ v, onPress }: { v: Status; onPress?: () => void }) {
  const by = typeof v.by === 'string' ? { name: 'You', hue: 180 } : v.by;
  const left = Math.max(0, Math.round((v.expiresAt - Date.now()) / 3600_000));
  return (
    // A Mood still in the outbox isn't tappable (nothing to open yet); its banner says it's sending or failed.
    <Pressable onPress={onPress} disabled={!onPress} accessibilityRole={onPress ? 'button' : undefined} accessibilityLabel={v.pending ? (v.failed ? 'Mood failed to send' : 'Mood sending when online') : undefined} style={{ width: '48%' }}>
      <View style={[s.tile, { backgroundColor: v.bg ?? CC.teal }]}>
        {v.media ? <MoodThumb uri={v.media.url} kind={v.media.kind} /> : null}
        {v.pending ? <View style={{ position: 'absolute', top: 10, left: 10, right: 10, backgroundColor: 'rgba(0,0,0,.55)', borderRadius: R.sm, padding: 6 }}><Text style={{ color: '#fff', fontWeight: '700', fontSize: 11 }}>{v.failed ? `Failed · ${v.failed}` : v.progress ? `Uploading ${Math.round(v.progress * 100)}%` : 'Waiting to post…'}</Text></View> : null}
        {v.media ? (v.text ? <Text style={{ color: '#fff', fontWeight: '700', fontSize: 13, position: 'absolute', left: 10, right: 10, bottom: 40, textShadowColor: '#000', textShadowRadius: 6 }} numberOfLines={2}>{v.text}</Text> : null) : v.kind === 'mood' && v.moji ? <BubbleMoji id={v.moji} size={70} /> : <Text style={{ color: '#fff', fontWeight: '700', fontSize: 17 }} numberOfLines={5}>{v.text}</Text>}
        <View style={{ position: 'absolute', left: 10, bottom: 10, right: 10, flexDirection: 'row', alignItems: 'center', gap: 6 }}><CAvatar name={by.name} h={by.hue} size={24} /><Text style={{ color: '#fff', fontWeight: '700', fontSize: 12, flex: 1 }} numberOfLines={1}>{by.name}</Text><Text style={{ color: 'rgba(255,255,255,.8)', fontSize: 10, fontWeight: '700' }}>{left}h · {v.audience}</Text></View>
      </View>
    </Pressable>
  );
}
export function StatusCompose({ navigation }: any) {
  const mediaOn = useFeature('moodMedia'); const statusH = useLimit('statusHours', 24); const [hours, setHours] = useState<number | null>(null);   // #335 end sooner
  // V7 media: pick several photos/videos at once — each becomes its own Mood, in tray order.
  const tray = useMediaTray(10); const file: PickedMedia | null = tray.items[0]?.file ?? null;
  const circleOn = useFeature('moodCircle'); const squad = useChat(s => s.friends); const [picker, setPicker] = useState<'only' | 'hide' | null>(null); useEffect(() => { if (picker && !squad.length && online()) chat.loadFriends().catch(() => {}); }, [picker]); const [pickedIds, setPickedIds] = useState<string[]>([]); const [hideIds, setHideIds] = useState<string[]>([]);
  const [kind, setKind] = useState<'text' | 'mood' | 'photo' | 'video' | 'voice'>('text'); const [voiceClip, setVoiceClip] = useState<{ uri: string; durationSec: number } | null>(null); const [text, setText] = useState(''); const [bg, setBg] = useState(BGS[0]); const [moji, setMoji] = useState(17); const [aud, setAud] = useState('friends'); const [cat, setCat] = useState('Chatty');
  const { toast, show } = useCToast(); const moMood = useMotion('hush.post_a_mood'); const [moodN, setMoodN] = useState(0);
  const rec = useVoiceRecorder(f => setVoiceClip({ uri: f.uri, durationSec: Math.min(60, f.durationSec) }), m => show(m, true));  // EM-12-081 voice Mood, ≤60 s
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={$t("app.chat.screens.People.new_mood", "New Mood")} sub={`${statusH} hours · you choose who sees it`} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}><CChip label={$t("app.chat.screens.People.text_mood", "Text Mood")} icon="edit" active={kind === 'text'} onPress={() => setKind('text')} /><CChip label={$t("app.chat.screens.People.emoji_mood", "Emoji Mood")} icon="spark" active={kind === 'mood'} onPress={() => setKind('mood')} />{mediaOn ? <CChip label={$t("app.chat.screens.People.voice_mood", "Voice Mood")} icon="mic" active={kind === 'voice'} onPress={() => setKind('voice')} /> : null}{mediaOn ? <CChip label={$t("app.chat.screens.People.photo_video", "Photo / Video")} icon="camera" active={kind === 'photo' || kind === 'video'} onPress={() => setKind(file?.kind === 'video' ? 'video' : 'photo')} /> : null}</View>
      {kind === 'voice' ? (<View style={[s.preview, { backgroundColor: CC.teal, gap: 10 }]}>
        {voiceClip ? <><VoicePlayer uri={voiceClip.uri} me durationSec={voiceClip.durationSec} /><CBtn small kind="ghost" title={$t("app.chat.screens.People.record_again", "Record again")} onPress={() => setVoiceClip(null)} /></>
          : <CBtn title={rec.on ? 'Stop (max 60 s)' : 'Hold the mic: tap to record'} icon="mic" onPress={() => (rec.on ? rec.stop(true) : rec.start())} />}
      </View>) : (kind === 'photo' || kind === 'video') ? (<>
        <View style={[s.preview, { backgroundColor: '#000', padding: 0, overflow: 'hidden' }]}>{file ? (file.kind === 'image' ? <Image source={{ uri: file.uri }} style={{ width: '100%', height: '100%' }} resizeMode="cover" /> : <MoodVideo uri={file.uri} h={240} />) : <Text style={{ color: '#fff', fontWeight: '700' }}>{$t("app.chat.screens.People.pick_a_photo_or_video", "Pick a photo or video")}</Text>}</View>
        <View style={{ marginVertical: S.md }}>
          <MediaTray tray={tray} tone="hush" editable={false} camera={Platform.OS !== 'web'} onError={m => show(m, true)} />
          {tray.items.length > 1 ? <Text style={[ct.small, { marginTop: S.xs }]}>{tray.items.length} {$t("app.chat.screens.People.items", "items →")} {tray.items.length} {$t("app.chat.screens.People.moods", "Moods")}</Text> : null}
        </View>
        <CInput value={text} onChangeText={setText} placeholder={$t("app.chat.screens.People.add_a_caption_optional", "Add a caption (optional)")} maxLength={300} />
      </>) : (<>
      <View style={[s.preview, { backgroundColor: bg }]}>{kind === 'mood' ? <BubbleMoji id={moji} size={120} /> : <Text style={{ color: '#fff', fontWeight: '700', fontSize: 24, textAlign: 'center' }}>{text || 'Type your Vibe…'}</Text>}</View>
      <View style={{ flexDirection: 'row', gap: S.sm, marginVertical: S.md }}>{BGS.map(b => <Pressable key={b} accessibilityRole="button" accessibilityState={{ selected: bg === b }} onPress={() => setBg(b)} accessibilityLabel={`Background ${b}`} style={{ width: 36, height: 36, borderRadius: 12, backgroundColor: b, borderWidth: bg === b ? 3 : 0, borderColor: CC.sun }} />)}</View>
      {kind === 'text' ? <CInput value={text} onChangeText={setText} placeholder={$t("app.chat.screens.People.what_s_the_vibe", "What's the vibe?")} multiline maxLength={200} /> : (<>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6 }}>{BUBBLE_CATEGORIES.map(c => <CChip key={c} label={c} active={cat === c} onPress={() => setCat(c)} />)}</ScrollView>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 10 }}>{BUBBLEMOJI.filter(b => b.category === cat).slice(0, 30).map(b => <Pressable key={b.id} accessibilityRole="button" accessibilityState={{ selected: moji === b.id }} onPress={() => setMoji(b.id)} style={[s.moji, moji === b.id && { borderColor: CC.teal }]} accessibilityLabel={b.name}><BubbleMoji id={b.id} size={36} /></Pressable>)}</View>
      </>)}
      </>)}
      <Text style={[ct.tiny, { marginBottom: S.sm }]}>{$t("app.chat.screens.People.who_can_see_it", "WHO CAN SEE IT")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}>{[['close', 'Inner Circle', 'shield'], ['friends', 'Friends', 'friends'], ['public', 'Everyone', 'globe'], ...(circleOn ? [['selected', `Only…${pickedIds.length ? ` (${pickedIds.length})` : ''}`, 'user']] : [])].map(([k, l, i]) => <CChip key={k} label={l} icon={i as any} active={aud === k} onPress={() => { setAud(k); if (k === 'selected') setPicker('only'); }} />)}
        {circleOn ? <CChip label={`Hide from${hideIds.length ? ` (${hideIds.length})` : '…'}`} icon="eye" active={!!hideIds.length} onPress={() => setPicker('hide')} /> : null}</View>
      {picker ? <CCard style={{ marginBottom: S.md }}>
        <Text style={[ct.h3, { marginBottom: 6 }]}>{picker === 'only' ? 'Only these people see it' : 'Hide this Mood from'}</Text>
        {squad.length ? squad.map(f => { const list = picker === 'only' ? pickedIds : hideIds; const on = list.includes(f.id); const set = picker === 'only' ? setPickedIds : setHideIds;
          return <Pressable key={f.id} onPress={() => set(on ? list.filter(x => x !== f.id) : [...list, f.id])} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: S.sm }} accessibilityRole="checkbox" accessibilityState={{ checked: on }}>
            <CAvatar name={f.name} h={f.hue ?? 190} size={32} /><Text style={[ct.h3, { flex: 1, fontSize: 15 }]} numberOfLines={1}>{f.name}</Text>
            <View style={{ width: 22, height: 22, borderRadius: 7, borderWidth: 2, borderColor: on ? CC.teal : CC.line, backgroundColor: on ? CC.teal : 'transparent', alignItems: 'center', justifyContent: 'center' }}>{on ? <ChatIcon name="check" size={14} color="#fff" /> : null}</View>
          </Pressable>; }) : <Text style={ct.small}>{$t("app.chat.screens.People.add_friends_to_your_squad_first", "Add friends to your Squad first.")}</Text>}
        <CBtn small kind="ghost" title={$t("app.chat.screens.People.done", "Done")} style={{ marginTop: S.sm }} onPress={() => setPicker(null)} />
      </CCard> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: S.sm }}>{[1, 6, 12, 24, 48, 72].filter(h => h <= statusH).map(h => <CChip key={h} label={h === statusH ? `${h} h (default)` : `${h} h`} active={(hours ?? statusH) === h} onPress={() => setHours(h === statusH ? null : h)} />)}</View>
      <Fx on={moMood} kind="pop" changesOnly trigger={moodN}><CBtn title={$t("app.chat.screens.People.share_mood", "Share Mood")} icon="send" onPress={() => { if (kind === 'text' && !text.trim()) return show('Write something first', true); const media = kind === 'photo' || kind === 'video'; if (media && !file) return show('Pick a photo or video first', true); if (kind === 'voice' && !voiceClip) return show('Record your voice first', true); if (tray.isLocked()) return; const release = tray.hold(); const base = { text: text.trim(), moji: kind === 'mood' ? moji : undefined, bg, audience: aud, ...(aud === 'selected' ? { audienceIds: pickedIds } : {}), ...(hideIds.length ? { hideFrom: hideIds } : {}) }; (aud === 'selected' && !pickedIds.length ? Promise.reject(new Error('Pick at least one person')) : Promise.resolve()).then(async () => { if (kind === 'voice') return chat.postStatus({ kind: 'voice', ...base }, { uri: voiceClip!.uri, name: 'mood.m4a', mime: 'audio/mp4', size: 0 } as any); if (!media) return chat.postStatus({ kind: kind as any, ...base }); for (const it of tray.items) await chat.postStatus({ kind: it.file.kind === 'video' ? 'video' : 'photo', ...base }, { uri: it.file.uri, name: it.file.name, mime: it.file.mime, size: it.file.size }); }).then(() => { show(tray.items.length > 1 ? `${tray.items.length} Moods shared for ${statusH}h` : `Mood shared for ${statusH}h`); setMoodN(n => n + 1); setTimeout(() => navigation.goBack(), 600); }).catch(e => show(e.message, true)).finally(release); }} /></Fx>
    </CScreen>{toast}</View>
  );
}
export function StatusView({ navigation, route }: any) {
  useEffect(() => { chat.ensure(); }, []);
  const moRep = useMotion('hush.report_sent'); const [reported, setReported] = useState(0);   // status only: a check, nothing decorative
  const st = useChat(); const v = st.statuses.find(x => x.id === route?.params?.id); const [r, setR] = useState(''); const [full, setFull] = useState(false); const { toast, show } = useCToast();
  // Story-style playback: progress bar, hold anywhere to pause, auto-advance to this person's next Mood.
  const [pct, setPct] = useState(0); const [paused, setPaused] = useState(false); const [reacted, setReacted] = useState<number | null>(null);
  const [viewers, setViewers] = useState<{ count: number; reactions: number; items: any[] } | null>(null); const [showViewers, setShowViewers] = useState(false);
  const isVideo = v?.media?.kind === 'video'; const mineV = !!v && typeof v.by === 'string'; const circleOnV = useFeature('moodCircle');
  useEffect(() => { setPct(0); setReacted(null); if (!v) return;
    if (mineV) call<any>('GET', `/status/${v.id}/viewers`).then(setViewers).catch(() => {}); else call('POST', `/status/${v.id}/view`).catch(() => {}); }, [v?.id]);
  useEffect(() => { if (!v || paused || isVideo || showViewers || r) return; const t = setInterval(() => setPct(x => Math.min(1, x + 0.1 / 6)), 100); return () => clearInterval(t); }, [v?.id, paused, isVideo, showViewers, r]);
  useEffect(() => { if (pct < 1 || !v) return; const same = st.statuses.filter(x => JSON.stringify(x.by) === JSON.stringify(v.by)); const i = same.findIndex(x => x.id === v.id);
    if (same[i + 1]) navigation.setParams({ id: same[i + 1].id }); else navigation.goBack(); }, [pct]);
  if (!v) return <CScreen><CHeader title={$t("app.chat.screens.People.vibe", "Vibe")} /><Text style={ct.small}>{$t("app.chat.screens.People.this_mood_has_expired", "This Mood has expired.")}</Text></CScreen>;
  const mine = mineV; const by = mine ? { name: 'You', hue: 180 } : (v.by as any);
  const react = (m: number) => call('POST', `/status/${v.id}/view`, { moji: m }).then(() => { setReacted(m); show('Reaction sent'); }).catch(e => show(e.message, true));
  return (
    <View style={{ flex: 1, backgroundColor: v.media ? '#000' : v.bg ?? CC.teal }}>
      <CScreen>
        {!isVideo ? <View style={{ height: 3, borderRadius: 2, backgroundColor: 'rgba(255,255,255,.3)', marginBottom: 10, overflow: 'hidden' }} accessibilityLabel={paused ? 'Paused' : 'Playing'}><View style={{ width: `${pct * 100}%`, height: 3, backgroundColor: '#fff' }} /></View> : null}
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}><CIconBtn name="back" label={$t("app.chat.screens.People.back", "Back")} onPress={() => navigation.goBack()} /><CAvatar name={by.name} h={by.hue} size={38} /><View style={{ flex: 1 }}><Text style={[ct.h3, { color: '#fff' }]}>{by.name}</Text><Text style={{ color: 'rgba(255,255,255,.8)', fontSize: 12, fontWeight: '700' }}>{when(v.at)} · {v.audience}</Text></View></View>
        <Pressable onPressIn={() => setPaused(true)} onPressOut={() => setPaused(false)} delayLongPress={200} accessibilityHint={$t("app.chat.screens.People.hold_to_pause", "Hold to pause")} style={{ alignItems: 'center', justifyContent: 'center', minHeight: 420 }}>{v.media ? (<View style={{ width: '100%' }}>
          {v.media.kind === 'image' ? <Pressable accessibilityRole="button" onPress={() => setFull(!full)} accessibilityLabel={$t("app.chat.screens.People.photo_mood", "Photo Mood")}><Image source={{ uri: absUrl(v.media.url) }} style={{ width: '100%', height: full ? 560 : 440, borderRadius: R.lg }} resizeMode="contain" /></Pressable> : (v.media.kind as string) === 'audio' || /^audio\//.test(v.media.mime ?? '') ? <View style={{ width: '90%', padding: 20, borderRadius: R.lg, backgroundColor: 'rgba(255,255,255,.12)' }} accessibilityLabel={$t("app.chat.screens.People.voice_mood", "Voice Mood")}><VoicePlayer uri={absUrl(v.media.url)} me durationSec={v.media.durationSec ?? undefined} /></View> : <MoodVideo uri={v.media.url} h={440} />}
          {v.text ? <Text style={{ color: '#fff', fontWeight: '700', fontSize: 18, textAlign: 'center', marginTop: 10 }}>{v.text}</Text> : null}
        </View>) : v.kind === 'mood' && v.moji ? <BubbleMoji id={v.moji} size={180} /> : <Text style={{ color: '#fff', fontWeight: '700', fontSize: 30, textAlign: 'center' }}>{v.text}</Text>}</Pressable>
        {mine && viewers ? <Pressable onPress={() => setShowViewers(!showViewers)} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, marginBottom: 10 }} accessibilityRole="button" accessibilityLabel={$t("app.chat.screens.People.viewers", "Viewers")}>
          <ChatIcon name="eye" size={18} color="#fff" /><Text style={{ color: '#fff', fontWeight: '700' }}>{viewers.count} {$t("app.chat.screens.People.viewed", "viewed ·")} {viewers.reactions} {$t("app.chat.screens.People.reacted", "reacted")}</Text></Pressable> : null}
        {mine && showViewers && viewers ? <CCard style={{ marginBottom: 10 }}>{viewers.items.length ? viewers.items.map((x, i) => <View key={i} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: 6 }}>
          <CAvatar name={x.user.name} h={x.user.hue ?? 190} size={30} /><Text style={[ct.h3, { flex: 1, fontSize: 14 }]} numberOfLines={1}>{x.user.name}</Text>{x.moji ? <BubbleMoji id={x.moji} size={26} /> : null}<Text style={ct.small}>{when(x.at)}</Text></View>) : <Text style={ct.small}>{$t("app.chat.screens.People.no_views_yet", "No views yet.")}</Text>}</CCard> : null}
        {!mine && circleOnV ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: 10 }}>
          <CChip icon="mute" label={`Mute ${by.name.split(' ')[0]}'s Moods`} onPress={() => call('POST', `/me/mood-mutes/${(v.by as any).id}`).then(() => { show('Muted — unmute in Hush settings → Privacy'); setTimeout(() => navigation.goBack(), 700); }).catch(e => show(e.message, true))} />
          <CChip icon="shield" label={$t("app.chat.screens.People.report", "Report")} onPress={() => call('POST', '/reports', { target: `status:${v.id}`, reason: 'Reported Mood' }).then(() => { setReported(x => x + 1); show('Thanks — our team will review this Mood'); }).catch(e => show(e.message, true))} />
        </View> : null}
        {!mine ? <View style={{ flexDirection: 'row', justifyContent: 'space-between', marginBottom: 10 }}>{CHAT_REACTIONS.map(m => <Pressable accessibilityRole="button" key={m} onPress={() => react(m)} accessibilityLabel={`React ${m}`} style={{ padding: S.xs, borderRadius: 14, backgroundColor: reacted === m ? 'rgba(255,255,255,.3)' : 'transparent' }}><BubbleMoji id={m} size={34} /></Pressable>)}</View> : null}
        {mine ? <CBtn kind="ghost" title={$t("app.chat.screens.People.delete_mood", "Delete Mood")} icon="close" onPress={() => chat.deleteStatus(v.id).then(() => navigation.goBack()).catch(e => show(e.message, true))} />
          : <View>{/* EM-12-083: react to a Vibe; arrives in your chat with them */}<View style={{ flexDirection: 'row', justifyContent: 'space-around', marginBottom: S.sm }}>{CHAT_REACTIONS.map(m => <Pressable key={m} accessibilityRole="button" accessibilityLabel={`React to this Vibe`} onPress={() => mayGoPlain(dmWith(useChat.getState().convs, by.id), 'share').then(() => call('POST', `/status/${v.id}/react`, { moji: m })).then(() => show('Reaction sent')).catch(e => show(e.message, true))}><BubbleMoji id={m} size={30} /></Pressable>)}</View><View style={{ flexDirection: 'row', gap: S.sm }}><View style={{ flex: 1 }}><CInput placeholder={`Reply privately to ${by.name.split(' ')[0]}`} value={r} onChangeText={setR} /></View><CBtn title={$t("app.chat.screens.People.send", "Send")} icon="send" onPress={() => r.trim() && chat.replyStatus(v.id, r.trim(), by.id).then(() => { setR(''); show('Reply sent to chat'); }).catch(e => show(e.message, true))} /></View></View>}
      </CScreen>{reported ? <Fx on={moRep} kind="stamp" trigger={reported} style={{ position: 'absolute', top: 120, alignSelf: 'center' }}><ChatIcon name="check" size={34} color="#fff" /></Fx> : null}{toast}
    </View>
  );
}

export function Towns({ navigation }: any) {
  const st = useChat(); const tr = useT(); const [code, setCode] = useState<Record<string, string>>({}); const { toast, show } = useCToast();
  const hoodsNetOn = useOutbox(s => s.online); const [rulesFor, setRulesFor] = useState<string | null>(null);      // every hook before the first return
  const pubOn = useConfig(x => publicGroupsOn(x.cfg.features));   // R44 #2 (OFF)
  const moHoods = useMotion('hush.hoods_groups'); const moJoin = useMotion('hush.join_group'); const [joinN, setJoinN] = useState(0);
  if (!online()) return <SignInNeeded navigation={navigation} />;
  const mine = st.towns.filter(t => t.role); const discover = st.towns.filter(t => !t.role);
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CTop title={tr('nav.Towns', 'Hoods')} right={<View style={{ flexDirection: 'row', gap: 6 }}><CIconBtn name="speaker" label={$t("app.chat.screens.People.channels", "Channels")} onPress={() => navigation.navigate('Channels')} /><CIconBtn name="plus" label={$t("app.chat.screens.People.start_a_hood", "Start a Hood")} onPress={() => navigation.navigate('CreateTown')} /></View>} />
      <OfflineNote what="Hoods" />
      {pubOn ? <CRow icon="chats" title={$t("app.chat.screens.People.public_group_chats", "Public group chats")} sub={`Group chats anyone can find · a Hood is a ${LABEL_HOOD.split(' ')[1].replace(/[()]/g, '')}`} onPress={() => navigation.navigate('PublicGroups')} /> : null}
      <Fx on={moJoin} kind="pop" changesOnly trigger={joinN}><Text style={[ct.tiny, { marginBottom: S.sm }]}>{$t("app.chat.screens.People.your_hoods", "YOUR HOODS ·")} {mine.length}</Text></Fx>
      <Fx on={moHoods} kind="rise" changesOnly trigger={mine.length}>{mine.map(t => (
        <CCard key={t.id} onPress={() => navigation.navigate('TownRoom', { id: t.id })} style={{ marginBottom: S.sm, flexDirection: 'row', alignItems: 'center', gap: S.md }}>
          <LinearGradient colors={[hue(t.hue, 70, 55), hue(t.hue + 50, 70, 40)]} style={s.townIcon}><ChatIcon name="towns" color="#fff" fill="rgba(255,255,255,.3)" /></LinearGradient>
          <View style={{ flex: 1 }}><Text style={ct.h3}>{t.name}</Text><Text style={ct.small}>{t.open ? 'Open Hood' : 'Secret Hood'} · {t.members} {$t("app.chat.screens.People.members", "members ·")} {t.role}</Text></View>
          {t.role === 'owner' ? <ChatIcon name="crown" size={18} color="#C98A00" /> : null}
        </CCard>))}</Fx>
      <Text style={[ct.tiny, { marginVertical: S.sm }]}>{$t("app.chat.screens.People.discover", "DISCOVER")}</Text>
      {!discover.length ? <Text style={ct.small}>{hoodsNetOn ? 'No new Hoods to discover right now.' : 'Discover loads when you’re back online.'}</Text> : null}
      {discover.map(t => (
        <CCard key={t.id} style={{ marginBottom: S.sm }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}>
            <LinearGradient colors={[hue(t.hue, 70, 55), hue(t.hue + 50, 70, 40)]} style={s.townIcon}><ChatIcon name={t.open ? 'towns' : 'lock'} color="#fff" fill="rgba(255,255,255,.3)" /></LinearGradient>
            <View style={{ flex: 1 }}><Text style={ct.h3}>{t.name}</Text><Text style={ct.small}>{t.about || (t.open ? 'Open Hood' : 'Invite only')} · {t.members} {$t("app.chat.screens.People.members_2", "members")}</Text></View>
          </View>
          {t.rules && rulesFor === t.id ? <View style={{ marginTop: 10, padding: S.md, borderRadius: 14, backgroundColor: CC.bg }}>
            <Text style={[ct.tiny, { marginBottom: 6 }]}>{$t("app.chat.screens.People.hood_rules", "HOOD RULES")}</Text><Text style={{ color: CC.ink, lineHeight: 20 }}>{t.rules}</Text>
            <CBtn small title={t.approval ? 'I accept · request to join' : 'I accept · join'} style={{ marginTop: 10 }} onPress={() => { setRulesFor(null); chat.joinTown(t.id, code[t.id], true).then((r: any) => { show(r?.requested ? `Request sent to ${t.name}'s moderators` : `Joined ${t.name}`); if (!r?.requested) setJoinN(n => n + 1); }).catch(e => show(e.message, true)); }} />
          </View> : null}
          {t.requested ? <Text style={[ct.small, { marginTop: 10 }]}>{$t("app.chat.screens.People.request_sent_waiting_for_a_moderator", "Request sent · waiting for a moderator")}</Text>
          : t.open ? <CBtn small title={t.approval ? 'Request to join' : 'Join'} icon="plus" style={{ marginTop: 10 }} onPress={() => t.rules ? setRulesFor(t.id) : chat.joinTown(t.id).then((r: any) => { show(r?.requested ? `Request sent to ${t.name}'s moderators` : `Joined ${t.name}`); if (!r?.requested) setJoinN(n => n + 1); }).catch(e => show(e.message, true))} />
            : <View style={{ flexDirection: 'row', gap: S.sm, marginTop: 10 }}><View style={{ flex: 1 }}><CInput placeholder={$t("app.chat.screens.People.invite_code", "Invite code")} value={code[t.id] ?? ''} onChangeText={v => setCode({ ...code, [t.id]: v })} autoCapitalize="characters" /></View><CBtn small title={$t("app.chat.screens.People.join", "Join")} onPress={() => chat.joinTown(t.id, code[t.id]).then(() => { show('Joined'); setJoinN(n => n + 1); }).catch(e => show(e.message, true))} style={{ height: 50 }} /></View>}
        </CCard>))}
    </CScreen>{toast}</View>
  );
}
export function CreateTown({ navigation }: any) {
  const [name, setName] = useState(''); const [about, setAbout] = useState(''); const [open, setOpen] = useState(true); const { toast, show } = useCToast();
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={$t("app.chat.screens.People.start_a_hood", "Start a Hood")} sub={$t("app.chat.screens.People.your_community_your_rules", "Your community, your rules")} />
      <CInput label={$t("app.chat.screens.People.hood_name", "Hood name")} value={name} onChangeText={setName} placeholder={$t("app.chat.screens.People.coimbatore_creators", "Coimbatore Creators")} />
      <CInput label={$t("app.chat.screens.People.about", "About")} value={about} onChangeText={setAbout} placeholder={$t("app.chat.screens.People.what_s_this_town_for", "What's this Town for?")} multiline />
      <CCard><CRow icon={open ? 'globe' : 'lock'} title={open ? 'Open Hood' : 'Secret Hood'} sub={open ? 'Anyone can find & join' : 'Join only with an invite code'} right={<CToggle value={open} onChange={setOpen} label={$t("app.chat.screens.People.open_town", "Open town")} />} /></CCard>
      <CBtn title={$t("app.chat.screens.People.start_hood", "Start Hood")} icon="towns" style={{ marginTop: S.lg }} onPress={() => { if (name.trim().length < 3) return show('Name needs 3+ characters', true); chat.createTown(name.trim(), open, about.trim()).then(t => navigation.replace('TownRoom', { id: t.id })).catch(e => show(e.message, true)); }} />
    </CScreen>{toast}</View>
  );
}
export function TownRoom({ route, navigation }: any) {
  const id = route?.params?.id; const st = useChat(); const t = st.towns.find(x => x.id === id); const [ch, setCh] = useState<string | null>(null); const [txt, setTxt] = useState(''); const [board, setBoard] = useState(''); const [newCh, setNewCh] = useState('');
  const { toast, show } = useCToast(); const watchOn = useFeature('hoodWatch');
  const [shut, setShut] = useState(false); const code: string | undefined = route?.params?.code || undefined;
  const enter = () => { setShut(false); chat.ensure(); chat.town(id).then(tt => setCh(c => c ?? tt.channels[0]?.id ?? null)).catch(e => setShut(e?.status === 404)); };
  useEffect(enter, [id]);
  useEffect(() => { if (!ch) return; chat.townMsgs(id, ch).catch(() => {}); const i = setInterval(() => chat.townMsgs(id, ch).catch(() => {}), 5000); return () => clearInterval(i); }, [ch]);
  if (!t && shut) return <View style={{ flex: 1 }}><TownJoin id={id} code={code} show={show} onIn={enter} />{toast}</View>;
  if (!t) return <CScreen><CHeader title={$t("app.chat.screens.People.town", "Town")} /><Text style={ct.small}>{$t("app.chat.screens.People.loading", "Loading…")}</Text></CScreen>;
  const admin = t.role === 'owner' || t.role === 'admin'; const isMod = admin || t.role === 'moderator'; const msgs = ch ? st.townMsgs[`${id}/${ch}`] ?? [] : [];
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={t.name} sub={`${t.open ? 'Open' : 'Secret'} Town · ${t.members} members · you are ${t.role ?? 'visitor'}`} />
      {t.role ? null : <TownJoin id={id} code={code} town={t} show={show} onIn={enter} />}
      {t.board.length || admin ? (
        <CCard style={{ marginBottom: S.md, backgroundColor: CC.sunSoft, borderColor: CC.sun }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6, marginBottom: 6 }}><ChatIcon name="board" size={18} color="#C98A00" /><Text style={ct.h3}>{$t("app.chat.screens.People.hood_board", "Hood Board")}</Text></View>
          {t.board.map(b => <View key={b.id} style={{ flexDirection: 'row', alignItems: 'flex-start', gap: S.sm, marginBottom: S.xs }}><Text style={{ fontWeight: '600', flex: 1 }}>• {b.text}</Text>
            {isMod ? <Pressable accessibilityRole="button" onPress={() => call('DELETE', `/towns/${id}/board/${b.id}`).then(() => { show('Board post removed'); chat.town(id).catch(() => {}); }).catch(e => show(e.message, true))} hitSlop={8} accessibilityLabel={$t("app.chat.screens.People.remove_board_post", "Remove board post")}><ChatIcon name="close" size={14} color={CC.inkSoft} /></Pressable> : null}</View>)}
          {admin ? <View style={{ flexDirection: 'row', gap: S.sm, marginTop: 6 }}><View style={{ flex: 1 }}><CInput placeholder={$t("app.chat.screens.People.post_an_announcement", "Post an announcement")} value={board} onChangeText={setBoard} /></View><CBtn small title={$t("app.chat.screens.People.post", "Post")} kind="ink" style={{ height: 50 }} onPress={() => board.trim() && chat.townBoard(id, board.trim()).then(() => setBoard('')).catch(e => show(e.message, true))} /></View> : null}
        </CCard>) : null}
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm }} style={{ marginBottom: S.md }}>{t.channels.map(c => <CChip key={c.id} label={c.name} icon="hash" active={ch === c.id} onPress={() => setCh(c.id)} />)}</ScrollView>
      {msgs.map(m => { const by = typeof m.from === 'string' ? { name: 'You', hue: 180 } : m.from; return (
        <Pressable key={m.id} onLongPress={isMod ? () => call('DELETE', `/towns/${id}/messages/${m.id}`).then(() => { show('Message removed'); chat.townMsgs(id, ch!).catch(() => {}); }).catch(e => show(e.message, true)) : undefined} delayLongPress={450} accessibilityHint={isMod ? 'Long-press to remove' : undefined}>
        <View style={{ flexDirection: 'row', gap: 10, marginBottom: 10 }}><CAvatar name={by.name} h={by.hue} size={34} /><View style={{ flex: 1 }}><Text style={{ fontWeight: '700', color: CC.ink }}>{by.name} <Text style={ct.small}>{when(m.at)}</Text></Text><Text style={{ fontWeight: '500', marginTop: 2 }}>{m.text}</Text></View></View></Pressable>); })}
      {!msgs.length ? <Text style={ct.small}>{$t("app.chat.screens.People.no_messages_in_this_channel_yet", "No messages in this channel yet.")}</Text> : null}
      {t.role ? <View style={{ flexDirection: 'row', gap: S.sm, marginTop: 10 }}><View style={{ flex: 1 }}><CInput placeholder={`Message #${t.channels.find(c => c.id === ch)?.name ?? ''}`} value={txt} onChangeText={setTxt} /></View><CBtn title={$t("app.chat.screens.People.send", "Send")} icon="send" style={{ height: 50 }} onPress={() => ch && txt.trim() && chat.townSend(id, ch, txt.trim()).then(() => setTxt('')).catch(e => show(e.message, true))} /></View> : null}
      {admin ? (
        <CCard style={{ marginTop: 14 }}>
          <Text style={ct.h3}>{$t("app.chat.screens.People.hood_guard_admin_tools", "Hood Guard · admin tools")}</Text>
          {watchOn ? <HoodRules tid={id} t={t} show={show} /> : null}
          {require('../../lib/config').feature('regionalCommunities') ? <CRow icon="pin" title={$t("app.chat.screens.People.hood_region", "Hood region")} sub={$t("app.chat.screens.People.tag_a_state_so_people_nearby_can_find_th", "Tag a state so people nearby can find this Hood")} right={<CBtn small kind="ghost" title={$t("app.chat.screens.People.set", "Set")} onPress={() => navigation.navigate('RegionalHoods', { townId: id })} />} /> : null}
          <CRow icon="link" title={t.invite ? `Invite code: ${t.invite}` : 'No invite code yet'} sub={$t("app.chat.screens.People.rotating_revokes_the_old_code", "Rotating revokes the old code")} right={<CBtn small kind="ghost" title={t.invite ? 'Rotate' : 'Create'} onPress={() => chat.townInvite(id).then(() => show('Invite code updated')).catch(e => show(e.message, true))} />} />
          <View style={{ flexDirection: 'row', gap: S.sm }}><View style={{ flex: 1 }}><CInput placeholder={$t("app.chat.screens.People.new_topic_room_name", "New topic room name")} value={newCh} onChangeText={setNewCh} /></View><CBtn small title={$t("app.chat.screens.People.add_room", "Add room")} kind="ink" style={{ height: 50 }} onPress={() => newCh.trim() && chat.townChannel(id, newCh.trim()).then(() => setNewCh('')).catch(e => show(e.message, true))} /></View>
        </CCard>) : null}
      {t.role && t.role !== 'owner' ? <CBtn kind="ghost" title={$t("app.chat.screens.People.leave_hood", "Leave Hood")} icon="close" style={{ marginTop: S.md }} onPress={() => chat.leaveTown(id).then(() => show('Left town')).catch(e => show(e.message, true))} /> : null}
      {watchOn && isMod && (t.pending ?? 0) > 0 ? <HoodRequests tid={id} show={show} /> : null}
      {t.role ? <HoodMembers tid={id} myRole={t.role} show={show} /> : null}
    </CScreen>{toast}</View>
  );
}
const RANK: Record<string, number> = { member: 0, moderator: 1, admin: 2, owner: 3 };
/** Hood Watch: house rules + "approve new members" switch (admins/owner). */
function HoodRules({ tid, t, show }: { tid: string; t: Town; show: (m: string, err?: boolean) => void }) {
  const [rules, setRules] = useState(t.rules ?? ''); const [approval, setApproval] = useState(!!t.approval);
  const save = (patch: any) => call('PATCH', `/towns/${tid}/settings`, patch).then(() => { show('Hood settings saved'); chat.town(tid).catch(() => {}); }).catch(e => show(e.message, true));
  return (<View style={{ marginVertical: S.sm }}>
    <CRow icon="shield" title={$t("app.chat.screens.People.approve_new_members", "Approve new members")} sub={$t("app.chat.screens.People.join_requests_wait_for_a_moderator", "Join requests wait for a moderator")} right={<CToggle value={approval} onChange={v => { setApproval(v); save({ approval: v }); }} label={$t("app.chat.screens.People.approve_new_members", "Approve new members")} />} />
    <CInput label={$t("app.chat.screens.People.house_rules_members_accept_these_to_join", "House rules (members accept these to join)")} value={rules} onChangeText={setRules} multiline maxLength={2000} placeholder={$t("app.chat.screens.People.be_kind_no_spam_stay_on_topic", "Be kind. No spam. Stay on topic.")} />
    <CBtn small kind="ink" title={$t("app.chat.screens.People.save_rules", "Save rules")} onPress={() => save({ rules })} />
  </View>);
}
/** Hood Watch: pending join requests, approve / reject (moderators and up). */
function HoodRequests({ tid, show }: { tid: string; show: (m: string, err?: boolean) => void }) {
  const [rows, setRows] = useState<any[] | null>(null);
  const load = () => call<any[]>('GET', `/towns/${tid}/requests`).then(setRows).catch(e => show(e.message, true));
  usePulled(() => load());
  useEffect(() => { load(); }, [tid]);
  const decide = (uid: string, d: 'approve' | 'reject') => (d === 'approve' ? call('POST', `/towns/${tid}/requests/${uid}/approve`) : call('POST', `/towns/${tid}/requests/${uid}/reject`)).then(() => { show(d === 'approve' ? 'Approved — welcome message sent' : 'Request declined'); load(); chat.town(tid).catch(() => {}); }).catch(e => show(e.message, true));
  if (!rows?.length) return null;
  return (<CCard style={{ marginTop: 14 }}>
    <Text style={[ct.h3, { marginBottom: 6 }]}>{$t("app.chat.screens.People.join_requests", "Join requests ·")} {rows.length}</Text>
    {rows.map(r => <View key={r.user.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: S.sm, borderTopWidth: 1, borderTopColor: CC.line }}>
      <CAvatar name={r.user.name} h={r.user.hue ?? 190} size={34} />
      <View style={{ flex: 1 }}><Text style={[ct.h3, { fontSize: 15 }]} numberOfLines={1}>{r.user.name}</Text><Text style={ct.small} numberOfLines={2}>{r.note || r.user.handle}</Text></View>
      <CBtn small title={$t("app.chat.screens.People.approve", "Approve")} onPress={() => decide(r.user.id, 'approve')} /><CBtn small kind="ghost" title={$t("app.chat.screens.People.decline", "Decline")} onPress={() => decide(r.user.id, 'reject')} />
    </View>)}
  </CCard>);
}
/** Hood member list with moderation: mods+ can remove or ban anyone ranked below them; the owner sets roles. */
function HoodMembers({ tid, myRole, show }: { tid: string; myRole: string; show: (m: string, err?: boolean) => void }) {
  const [open, setOpen] = useState(false); const [data, setData] = useState<{ total: number; items: any[]; nextOffset: number | null } | null>(null);
  const load = (offset = 0) => call<any>('GET', `/towns/${tid}/members?offset=${offset}`).then(r => setData(d => (offset && d ? { ...r, items: [...d.items, ...r.items] } : r))).catch(e => show(e.message, true));
  const [bans, setBans] = useState<any[]>([]); const loadBans = () => call<any[]>('GET', `/towns/${tid}/bans`).then(setBans).catch(() => setBans([]));
  useEffect(() => { if (open && !data) load(); if (open && (RANK[myRole] ?? 0) >= 1) loadBans(); }, [open]);
  const mine = RANK[myRole] ?? 0;
  const act = (path: string, body: any, ok: string) => call('POST', path, body).then(() => { show(ok); load(); loadBans(); chat.town(tid).catch(() => {}); }).catch(e => show(e.message, true));
  return (
    <CCard style={{ marginTop: 14 }}>
      <Pressable onPress={() => setOpen(!open)} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }} accessibilityRole="button">
        <ChatIcon name="friends" size={20} color={CC.teal} /><Text style={[ct.h3, { flex: 1 }]}>{$t("app.chat.screens.People.members_3", "Members")}{data ? ` · ${data.total}` : ''}</Text><ChatIcon name={open ? 'close' : 'plus'} size={16} color={CC.inkSoft} />
      </Pressable>
      {open && data ? data.items.map(m => { const can = !m.me && mine >= 1 && (RANK[m.role] ?? 0) < mine; return (
        <View key={m.user.id} style={{ paddingVertical: S.sm, borderTopWidth: 1, borderTopColor: CC.line, marginTop: S.sm }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
            <CAvatar name={m.user.name} h={m.user.hue ?? 190} size={34} />
            <View style={{ flex: 1 }}><Text style={[ct.h3, { fontSize: 14 }]} numberOfLines={1}>{m.user.name}{m.me ? ' (you)' : ''}</Text><Text style={ct.small}>{m.user.handle} · {m.role}</Text></View>
            {m.role === 'owner' ? <ChatIcon name="crown" size={16} color="#C98A00" /> : null}
          </View>
          {can ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: S.sm }}>
            {myRole === 'owner' ? (['member', 'moderator', 'admin'] as const).filter(r => r !== m.role).map(r => <CChip key={r} label={`Make ${r}`} onPress={() => call('PATCH', `/towns/${tid}/members/${m.user.id}`, { role: r }).then(() => { show(`Now ${r}`); load(); }).catch(e => show(e.message, true))} />) : null}
            <CChip icon="close" label={$t("app.chat.screens.People.remove", "Remove")} onPress={() => act(`/towns/${tid}/members/${m.user.id}/kick`, {}, 'Removed from the Hood')} />
            <CChip icon="shield" label={$t("app.chat.screens.People.ban", "Ban")} onPress={() => act(`/towns/${tid}/members/${m.user.id}/ban`, { reason: 'Banned by moderators' }, 'Banned — they can’t rejoin')} />
          </View> : null}
        </View>); }) : null}
      {open && data?.nextOffset ? <CBtn small kind="ghost" title={$t("app.chat.screens.People.more_members", "More members")} style={{ marginTop: S.sm }} onPress={() => load(data.nextOffset!)} /> : null}
      {open && mine >= 1 && bans.length ? <View style={{ marginTop: S.md }}><Text style={[ct.tiny, { marginBottom: S.xs }]}>{$t("app.chat.screens.People.banned", "BANNED ·")} {bans.length}</Text>
        {bans.map(b => <View key={b.user.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: 6 }}>
          <Text style={[ct.h3, { flex: 1, fontSize: 14 }]} numberOfLines={1}>{b.user.name} <Text style={ct.small}>{b.reason}</Text></Text>
          <CBtn small kind="ghost" title={$t("app.chat.screens.People.unban", "Unban")} onPress={() => call('DELETE', `/towns/${tid}/bans/${b.user.id}`).then(() => { show('Unbanned — they can join again'); loadBans(); }).catch(e => show(e.message, true))} /></View>)}</View> : null}
    </CCard>
  );
}
const s = StyleSheet.create({
  mini: { width: 36, height: 36, borderRadius: 12, backgroundColor: CC.bg, alignItems: 'center', justifyContent: 'center' },
  card: { borderRadius: 30, padding: 22, alignItems: 'center' }, qr: { marginTop: S.lg, padding: 14, backgroundColor: '#fff', borderRadius: R.lg },
  tile: { height: 200, borderRadius: R.lg, padding: 14, alignItems: 'center', justifyContent: 'center', overflow: 'hidden' },
  preview: { height: 240, borderRadius: 26, alignItems: 'center', justifyContent: 'center', padding: 20 },
  moji: { padding: S.xs, borderRadius: 12, borderWidth: 2, borderColor: 'transparent', backgroundColor: CC.surface },
  townIcon: { width: 50, height: 50, borderRadius: R.md, alignItems: 'center', justifyContent: 'center' },
});
