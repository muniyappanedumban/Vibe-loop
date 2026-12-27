import { ClubCard, ClubTabs, ClubTop, RoleDot, type ClubView } from '../ClubLook';
import { PrintCard } from '../../engines/AreaLook';
import { sayWith } from '../../lib/sayWith';
import { TownRadar } from '../../components/engines/live27/crowd';      // live engines, 26 Dec (each OFF)
import { vfs, vsp } from '../../theme/tokens';
import { HoodPermsCard, HoodPick, useHoodPerms, type HoodPerms } from '../GroupPerms';
import { MoodByHand } from '../MoodByHand';
import { PartEnd, usePart } from '../PartEnd';
import { useSkyline } from '../../theme/skylineHooks';
import { inkOn } from '../../lib/contrast';
import { useStyles } from '../../theme/useStyles';
import { confirm } from '../../lib/dialog';
import { TownGroups } from '../TownGroups';
import { HoodSponsor } from '../HoodSponsor';
import { FindGroups, GroupLibrary, GroupTopics, GroupWelcome, InviteFriends, SparkCard } from '../CommunityTools';
import { colourName } from '../../lib/colourName';
import { TownJoin } from '../TownJoin';
import { HoodIdentity } from '../HoodIdentity';
import { CampusBuzz } from '../CampusBuzz';
import { t as $t, useSwitch } from '../../lib/config';
import { usePulled } from '../../lib/usePulled';
import { ReportFlag } from '../../components/ReportFlag';
import { useConfig } from '../../lib/config';
import { publicGroupsOn, LABEL_HOOD } from '../../lib/publicGroups';
import { R, S } from '../../theme/tokens';
import { Fx, useMotion } from '../../lib/motion';
import { Ev, Leaving, useLeave } from '../../lib/motionEvent';
import { useVoiceRecorder, VoicePlayer } from '../VoiceNote';
import { StatusBar } from 'expo-status-bar';
import React, { useEffect, useState } from 'react';
import { HushSponsoredRow } from '../../components/Sponsored';
import { View, Text, Pressable, ScrollView, StyleSheet, Share } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import QRCode from 'react-native-qrcode-svg';
import { CC, AQUA } from '../theme';
import { ChatIcon } from '../ChatIcon';
import { BubbleMoji } from '../BubbleMojiView';
import { BUBBLEMOJI, BUBBLE_CATEGORIES, CHAT_REACTIONS } from '../bubblemoji';
import { CScreen, CTop, CHeader, CIconBtn, CAvatar, CCard, CBtn, CChip, CRow, CInput, CToggle, useCToast, ct, when, hue } from '../ui';
import { FieldRow } from '../../components/FieldRow';
import { useChat, useChatParts, chat, Status, Town } from '../useChat';
import { asker, dmWith, mayGoPlain } from '../sealGate';
import { useSession, online, call } from '../../lib/api';
import { useT, useFeature, useLimit } from '../../lib/config';
import { useOutbox } from '../../lib/outbox';
import { profileLink } from '../../lib/links';
import { OfflineNote } from '../OfflineNote';
import { SnapCamera } from '../../components/SnapCamera'; import { SnapReview, type SnapTool } from '../../components/SnapReview'; import { moodModes, snapOn, type SnapMode } from '../../lib/snapFirst';
import { LookPicker, SwipeLooks } from '../../components/LookPicker'; import { LensOverlay } from '../../components/Lens'; import { LookPic } from '../../components/TrueLook'; import { VideoClip } from '../../components/VideoClip';
import { Icon, type IconName } from '../../components/Icon'; import { pickMany } from '../../lib/media';
import { PickedMedia, MoodThumb, MoodVideo, absUrl } from '../media';
import { MediaTray } from '../../components/MediaTray';
import { useMediaTray } from '../../lib/media';
import { AppState, Image, Platform } from 'react-native';
import { SignInNeeded } from './Chats';
import UpdatesSimple from './UpdatesSimple';
import PeopleSimple from './PeopleSimple';
import { CodePage } from './CodePage';
import { QrScan } from './QrJoin';
import { useSectionOn } from '../../lib/useSection';
import { PeopleFinder } from '../PeopleFinder';
import { isSimple, useSimple } from '../../lib/simple';
import { audienceName, loadMoodRules, MoodRules } from './Mood';
import { HoodBadges, HoodEventsRow } from './HoodEvents';
import { Mo } from '../../lib/motionKit';
import { VibeMeterCard } from '../../components/OwnScores';
import { TalkCardButton } from '../../components/VoiceBits';
import { FriendCodeCard } from '../FriendCode';
import { FriendRows } from '../../components/engines/FriendRows';
import { LitWindows } from '../../components/engines/live27/roadChat';
import { VibeLinkCard } from '../VibeLinkCard';
import { vibeCircleOn } from '../../lib/vibeModules';
import { TownBoardCard } from '../TownBoard';
import { TownPollsCard } from '../TownPolls';
import { TownCover, TownMediaTab } from '../TownMedia';
import { TownFilesCard } from '../TownFiles';
import { inr } from '../../lib/locale';

export function Friends(p: any) { const simple = useSimple(); return simple && online() ? <PeopleSimple {...p} /> : <FriendsFull {...p} />; }   // simple version: one People page
function FriendsFull({ navigation }: any) {
  const ask = useConfig(x => (x.cfg.features as any).findRequest === true); const page = useConfig(x => (x.cfg.features as any).hushPerson === true) || ask;      // a person's page in Hush, and one request with words (OFF)
  const person = (id: string) => navigation.navigate(page ? 'HushPerson' : 'CreatorProfile', { id });
  const s = useStyles(make_s, 'chat.People.s');
  const st = useChatParts('friends', 'incoming', 'outgoing'); const known = usePart('friends'); const tr = useT(); const { toast, show } = useCToast();
  const { going, leave } = useLeave('hush.r72_squad_moods_hoods_friend_removed_fold');   // R72 (OFF)
  const moReq = useMotion('hush.friend_request'); const moAccept = useMotion('hush.accept'); const moSquad = useMotion('hush.squad_list');
  const [sentN, setSentN] = useState(0); const [acceptN, setAcceptN] = useState(0);
  const circleOn = useConfig(s => vibeCircleOn(s.cfg.features));   // R167-05 (OFF)
  const connOn = useConfig(s => (s.cfg.features as any)?.connectionsCenter === true);   // R172 (a hook: before the early return)
  if (!online()) return <SignInNeeded navigation={navigation} />;
  const run = (p: Promise<any>, ok: string) => p.then(() => show(ok)).catch(e => show(e.message, true));
  const besties = st.friends.filter(f => f.bestie);
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CTop title={tr('nav.Friends', 'Squad')} right={<View style={{ flexDirection: 'row', gap: 6 }}>{connOn ? <CIconBtn name="friends" label={$t("app.chat.screens.People.connections", "Connections")} onPress={() => navigation.navigate('Connections')} /> : null}<CIconBtn name="qr" label={$t("app.chat.screens.People.my_code", "My code")} onPress={() => navigation.navigate('MyCode')} /></View>} />
      <Fx on={moReq} kind="pop" changesOnly trigger={sentN}><PeopleFinder navigation={navigation} known={false} right={p => st.friends.some(f => f.id === p.id) ? undefined
        : st.outgoing.some(o => o.to.id === p.id) ? <Text style={ct.small}>{$t('app.chat.screens.People.asked', 'Asked')}</Text>
        : ask ? <CBtn small title={$t('app.chat.screens.PeopleSimple.request', 'Request')} onPress={() => person(p.id)} />
        : <CBtn small title={$t("app.chat.screens.People.add", "Add")} icon="plus" onPress={() => chat.friendRequest('@' + p.handle.replace(/^@/, '')).then(() => { show($t('app.chat.screens.People.sent', 'Friend request sent')); setSentN(n => n + 1); }).catch(e => show(e.message, true))} />}
        onPick={p => person(p.id)} /></Fx>
      <FriendCodeCard show={show} /><FriendRows navigation={navigation} /><LitWindows navigation={navigation} />
      <VibeLinkCard show={show} navigation={navigation} />
      {circleOn ? <CCard style={{ marginBottom: S.md }}><CRow icon="friends" title={$t("app.screens.VibeCircle.title", "My Circle")} sub={$t("app.screens.VibeCircle.sub", "The friends you trust most")} onPress={() => navigation.navigate('VibeCircle')} /></CCard> : null}
      {besties.length ? (<><Text style={[ct.tiny, { marginBottom: S.sm }]}>{$t("app.chat.screens.People.besties", "Besties")}</Text>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.md }} style={{ marginBottom: 14 }}>
          {besties.map(f => <Pressable accessibilityRole="button" key={f.id} onPress={() => chat.newConv([f.id]).then(c => navigation.navigate('ChatRoom', { id: c.id }))} style={{ alignItems: 'center', width: 64 }}><CAvatar name={f.name} h={f.hue} size={54} ring online /><Text style={[ct.small, { marginTop: S.xs }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{f.name.split(' ')[0]}</Text></Pressable>)}
        </ScrollView></>) : null}
      {st.incoming.length ? (<><Text style={[ct.tiny, { marginBottom: S.sm }]}>{$t("app.chat.screens.People.requests", "Requests ·")} {st.incoming.length}</Text>
        {st.incoming.map(r => (
          <CCard key={r.id} style={{ marginBottom: S.sm, flexDirection: 'row', alignItems: 'center', gap: 10 }}>
            <CAvatar name={r.from.name} h={r.from.hue} /><Pressable disabled={!page} onPress={() => person(r.from.id)} accessibilityRole={page ? 'button' : undefined} style={{ flex: 1 }}><Text style={ct.h3}>{r.from.name}</Text><Text style={ct.small}>{r.from.handle} · {when(r.at)}</Text>{r.text ? <Text style={[ct.small, { color: CC.ink }]} numberOfLines={3}>{r.text}</Text> : null}</Pressable>
            <CBtn small title={$t("app.chat.screens.People.accept", "Accept")} onPress={() => chat.answer(r.id, true).then(() => { show(`You and ${r.from.name} are friends`); setAcceptN(n => n + 1); }).catch(e => show(e.message, true))} />
            <CIconBtn name="close" label={$t("app.chat.screens.People.decline", "Decline")} onPress={() => run(chat.answer(r.id, false), 'Declined')} />
          </CCard>))}</>) : null}
      {st.outgoing.length ? <Text style={[ct.small, { marginVertical: 6 }]}>{$t("app.chat.screens.People.waiting_on", "Waiting on:")} {st.outgoing.map(o => o.to.handle).join(', ')}</Text> : null}
      <Fx on={moAccept} kind="pop" changesOnly trigger={acceptN}><Text style={[ct.tiny, { marginVertical: S.sm }]}>{$t("app.chat.screens.People.all_friends", "All friends ·")} {known.got || st.friends.length ? st.friends.length : '–'}</Text></Fx>
      <Fx on={moSquad} kind="rise" changesOnly trigger={st.friends.length}>{st.friends.map(f => (<Leaving key={f.id} going={going.has(f.id)}>
        <CCard style={{ marginBottom: S.sm, padding: vsp(10) }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
            <CAvatar name={f.name} h={f.hue} size={46} uri={f.avatar} online={!!f.lastSeen && Date.now() - f.lastSeen < 120_000} />
            <View style={{ flex: 1 }}><Text style={ct.h3}>{f.name}{f.flame ? ` · flame ${f.flame}d` : ''} {f.close ? '· Inner Circle' : ''}</Text><Text style={ct.small} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{f.moodDrop?.text ? `Mood: ${f.moodDrop.text} · ` : ''}{f.handle}{f.bio ? ` · ${f.bio}` : ''}</Text></View>
            <Pressable hitSlop={{ top: 4, bottom: 4, left: 4, right: 4 }} accessibilityRole="button" onPress={() => run(chat.ping(f.id, 64, 'wave'), `Waved at ${f.name.split(' ')[0]}`)} accessibilityLabel={`Wave at ${f.name}`} style={s.mini}><ChatIcon name="wave" size={18} color={CC.teal} /></Pressable>
            <Pressable hitSlop={{ top: 4, bottom: 4, left: 4, right: 4 }} accessibilityRole="button" onPress={() => run(chat.ping(f.id, 17, 'heart'), 'Heart Ping sent')} accessibilityLabel={`Heart ping ${f.name}`} style={s.mini}><ChatIcon name="heart" size={18} color={CC.coral} /></Pressable>
            <Pressable hitSlop={{ top: 4, bottom: 4, left: 4, right: 4 }} accessibilityRole="button" onPress={() => chat.newConv([f.id]).then(c => navigation.navigate('ChatRoom', { id: c.id })).catch(e => show(e.message, true))} accessibilityLabel={`Message ${f.name}`} style={s.mini}><ChatIcon name="chats" size={18} color={CC.ink} /></Pressable>
          </View>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: S.sm }}>
            <CChip label={$t("app.chat.screens.People.inner_circle", "Inner Circle")} icon="shield" active={!!f.close} onPress={() => run(chat.friendFlag(f.id, { close: !f.close }), f.close ? 'Removed from Inner Circle' : 'Added to Inner Circle')} />
            <CChip label={$t("app.chat.screens.People.bestie", "Bestie")} icon="star" active={!!f.bestie} onPress={() => run(chat.friendFlag(f.id, { bestie: !f.bestie }), 'Updated')} />
            <CChip label={$t("app.chat.screens.People.thanks", "Thanks")} icon="heart" onPress={() => run(chat.ping(f.id, 233, 'thanks' as any), 'Thank You Tap sent')} />
            <CChip label={$t("app.chat.screens.People.celebrate", "Celebrate")} icon="spark" onPress={() => run(chat.ping(f.id, 42, 'celebrate' as any), 'Celebrate Tap sent')} />
            <CChip label={$t("app.chat.screens.People.remove_friend", "Remove friend")} icon="close" onPress={() => asker.ask(`Remove ${f.name} as a friend? They aren't told.`, 'Remove friend', 'Remove').then(yes => { if (yes && !going.has(f.id)) leave(f.id, () => run(chat.unfriend(f.id), `${f.name.split(' ')[0]} was removed`)); })} />
          </View>
        </CCard></Leaving>))}</Fx>
      {!st.friends.length ? <PartEnd part="friends" none={<Text style={ct.small}>{$t('app.chat.screens.People.no_friends_yet', 'No friends yet. Find someone with the box above.')}</Text>} /> : null}
    </CScreen>{toast}</View>
  );
}

export function MyCode(p: any) { const simple = useSimple(); const scan = useSectionOn('QrJoin'); return simple ? <CodePage first="mine" mine={top => <MyCodeFull top={top} />} scan={scan && online() ? top => <QrScan {...p} top={top} /> : undefined} /> : <MyCodeFull />; }   // simple version: My code and Scan on one page
export function MyCodeFull({ top }: { top?: React.ReactNode }) {
  const s = useStyles(make_s, 'chat.People.s');
  const sess = useSession(); const me = sess.accounts.find(a => a.id === sess.activeId); const handle = me?.handle ?? '@you'; const link = profileLink(handle);
  const ink = useSkyline('hush')?.c.onAccent ?? '#fff';   // the dark look's gradient is pale: white words on it could not be read
  return (
    <CScreen>
      {top ?? <CHeader title={$t("app.chat.screens.People.id_card", "ID Card")} sub={$t("app.chat.screens.People.share_this_instead_of_a_phone_number", "Share this instead of a phone number")} />}
      <LinearGradient colors={AQUA as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={s.card}>
        <CAvatar name={me?.name ?? $t('app.chat.screens.People.you', 'You')} h={me?.hue ?? 180} size={64} />
        <Text style={{ color: ink, fontWeight: '700', fontSize: vfs(22), marginTop: 10 }}>{me?.name}</Text>
        <Text style={{ color: ink, fontWeight: '700' }}>{handle}</Text>
        <Ev motionKey="hush.id_card" kind="pop"><View style={s.qr}><QRCode value={link} size={180} color="#0B1F24" backgroundColor="#fff" /></View></Ev>
        <Text style={{ color: ink, fontWeight: '700', marginTop: 10 }}>{link.replace('https://', '')}</Text>
      </LinearGradient>
      <CBtn title={$t("app.chat.screens.People.share_my_id_link", "Share my ID link")} icon="share" style={{ marginTop: S.lg }} onPress={() => Share.share({ message: `Find me on LoopVib: ${link}` }).catch(() => {})} />
    </CScreen>
  );
}

const BGS = ['#00B39B', '#14A8E6', '#FF6B5A', '#0B1F24', '#7B5CFF', '#FFC93C'];
export function Vibes(p: any) { const simple = useSimple(); return simple && online() ? <UpdatesSimple {...p} /> : <VibesFull {...p} />; }   // simple version: Updates = Moods, then channels
function VibesFull({ navigation }: any) {
  const st = useChatParts('statuses'); const known = usePart('statuses'); const tr = useT(); const sess = useSession(); useOutbox(s => s.items); const netOn = useOutbox(s => s.online); const pend = chat.pendingStatuses(); const mediaOn = useFeature('moodMedia'); const statusH = useLimit('statusHours', 24);
  const moRing = useMotion('hush.moods_ring');
  if (!online()) return <SignInNeeded navigation={navigation} />;
  const mine = st.statuses.filter(x => typeof x.by === 'string' || (x.by as any).id === sess.activeId); const others = st.statuses.filter(x => !mine.includes(x));
  return (
    <CScreen>
      <CTop title={tr('nav.Vibes', 'Moods')} right={<CIconBtn name="gear" label={$t("app.chat.screens.Mood.mood_settings", "Mood settings")} onPress={() => navigation.navigate('MoodSettings')} />} />
      <OfflineNote what="Moods" />
      <VibeMeterCard />
      <CCard onPress={() => navigation.navigate('StatusCompose')} style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, marginBottom: 14 }}>
        <LinearGradient colors={AQUA as any} style={{ width: 52, height: 52, borderRadius: 18, alignItems: 'center', justifyContent: 'center' }}><ChatIcon name="plus" color="#fff" /></LinearGradient>
        <View style={{ flex: 1 }}><Text style={ct.h3}>{mine.length ? `Your Moods · ${mine.length} active` : 'Share a Mood'}</Text><Text style={ct.small}>{mediaOn ? 'Photo, video, text or mood' : 'Text or mood'} · disappears after {statusH} {$t("app.chat.screens.People.hours", "hours")}</Text></View>
      </CCard>
      <Text style={[ct.tiny, { marginBottom: S.sm }]}>{$t("app.chat.screens.People.recent", "RECENT ·")} {known.got || others.length ? others.length : '–'}</Text>
      <Fx on={moRing} kind="rise" changesOnly trigger={others.length}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10 }}>
        {pend.map(v => <StatusTile key={v.id} v={v} />)}
        {[...mine, ...others].map(v => <StatusTile key={v.id} v={v} onPress={() => navigation.navigate('StatusView', { id: v.id })} />)}
      </View></Fx>
      {st.statuses.length ? <HushSponsoredRow place="hush_moods" /> : null}
      {!st.statuses.length ? <PartEnd part="statuses" none={<Text style={ct.small}>{netOn ? 'No Moods from your friends right now.' : 'Moods from your friends load when you’re back online.'}</Text>} /> : null}
    </CScreen>
  );
}
function StatusTile({ v, onPress }: { v: Status; onPress?: () => void }) {
  const s = useStyles(make_s, 'chat.People.s');
  const by = typeof v.by === 'string' ? { name: 'You', hue: 180 } : v.by;
  const fg = v.media ? '#FFFFFF' : inkOn(v.bg ?? CC.teal); const left = Math.max(0, Math.round((v.expiresAt - Date.now()) / 3600_000));
  return (
    // A Mood still in the outbox isn't tappable (nothing to open yet); its banner says it's sending or failed.
    <Pressable onPress={onPress} disabled={!onPress} accessibilityRole={onPress ? 'button' : undefined} accessibilityLabel={v.pending ? (v.failed ? 'Mood failed to send' : 'Mood sending when online') : undefined} style={{ width: '48%' }}>
      <View style={[s.tile, { backgroundColor: v.bg ?? CC.teal }]}>
        {v.media ? <MoodThumb uri={v.media.url} kind={v.media.kind} lens={v.media.lens} /> : null}
        {v.pending ? <View style={{ position: 'absolute', top: 10, left: 10, right: 10, backgroundColor: 'rgba(0,0,0,.55)', borderRadius: R.sm, padding: vsp(6) }}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(11) }}>{v.failed ? `Failed · ${v.failed}` : v.progress ? `Uploading ${Math.round(v.progress * 100)}%` : 'Waiting to post…'}</Text></View> : null}
        {v.media ? (v.text ? <Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(13), position: 'absolute', left: 10, right: 10, bottom: 40, textShadowColor: '#000', textShadowRadius: 6 }} numberOfLines={2}>{v.text}</Text> : null) : v.kind === 'mood' && v.moji ? <BubbleMoji id={v.moji} size={70} /> : <Text style={{ color: fg, fontWeight: '700', fontSize: vfs(17) }} numberOfLines={5}>{v.text}</Text>}
        <View style={{ position: 'absolute', left: 10, bottom: 10, right: 10, flexDirection: 'row', alignItems: 'center', gap: 6 }}><CAvatar name={by.name} h={by.hue} size={24} /><Text style={{ color: fg, fontWeight: '700', fontSize: vfs(12), flex: 1 }} numberOfLines={1}>{by.name}</Text><Text style={{ flexShrink: 1, color: fg, fontSize: vfs(10), fontWeight: '700' }}>{left}h · {audienceName(v.audience)}</Text></View>
      </View>
    </Pressable>
  );
}
export function StatusCompose({ navigation }: any) {
  const s = useStyles(make_s, 'chat.People.s'); const simple = useSimple(); const [more, setMore] = useState(false);   // simple version (duplicates row 9): the story page's order and words: what, caption, who, Share; the rest under More choices, and what is set there still counts
  const mediaOn = useFeature('moodMedia'); const statusH = useLimit('statusHours', 24); const [hours, setHours] = useState<number | null>(null);   // #335 end sooner
  // V7 media: pick several photos/videos at once — each becomes its own Mood, in tray order.
  const tray = useMediaTray(10); const file: PickedMedia | null = tray.items[0]?.file ?? null;
  const circleOn = useFeature('moodCircle'); const ghostOn = useConfig(s => (s.cfg.features as any).ghostMood === true); const squad = useChat(s => s.friends); const [picker, setPicker] = useState<'only' | 'hide' | null>(null); useEffect(() => { if (picker && !squad.length && online()) chat.loadFriends().catch(() => {}); }, [picker]); const [pickedIds, setPickedIds] = useState<string[]>([]); const [hideIds, setHideIds] = useState<string[]>([]);
  const [kind, setKind] = useState<'text' | 'mood' | 'photo' | 'video' | 'voice'>('text'); const [voiceClip, setVoiceClip] = useState<{ uri: string; durationSec: number } | null>(null); const [text, setText] = useState(''); const [bg, setBg] = useState(BGS[0]); const [moji, setMoji] = useState(17); const [aud, setAud] = useState('friends'); const [cat, setCat] = useState('Chatty');
  const [rules, setRules] = useState<MoodRules | null>(null);   // what staff allow, and this person's own usual choices
  useEffect(() => { if (online()) loadMoodRules().then(r => { setRules(r); setAud(a => (a === 'friends' && (r.mood.audience !== 'selected' || r.moodCircle) ? r.mood.audience : a)); setHours(h => h ?? (r.mood.hours && r.mood.hours < r.maxHours ? r.mood.hours : null)); }).catch(() => {}); }, []);
  const { toast, show } = useCToast(); const moMood = useMotion('hush.post_a_mood'); const [moodN, setMoodN] = useState(0);
  const handOn = useFeature('moodByHand') && mediaOn && (rules?.photo ?? true); const [hand, setHand] = useState(false);   // CALLS_15DEC #21 (OFF): made by hand, then shared as a photo Mood
  const rec = useVoiceRecorder(f => setVoiceClip({ uri: f.uri, durationSec: Math.min(60, f.durationSec) }), m => show(m, true));  // EM-12-081 voice Mood, ≤60 s
  // One page (features.snapFirst, OFF; owner 27 Dec): the camera first, then the picture, clip, words or voice over the whole screen. What stands below is "All settings".
  const snap = useConfig(x => snapOn(x.cfg.features)); const [busy, setBusy] = useState(false), [all, setAll] = useState(false), [way, setWay] = useState<SnapMode | null>(null), [lens, setLens] = useState('none'), [power, setPower] = useState(1), [looks, setLooks] = useState(false), [moods, setMoods] = useState(false);
  const lensNow = lens === 'none' || power >= 1 ? lens : `${lens}@${power}`;
  const share = () => { if (kind === 'text' && !text.trim()) return show($t('app.chat.screens.People.write_something_first', 'Write something first'), true); const media = kind === 'photo' || kind === 'video'; if (media && !file) return show($t('app.chat.screens.People.pick_a_photo_or_video_first', 'Pick a photo or video first'), true); if (kind === 'voice' && !voiceClip) return show($t('app.chat.screens.People.record_your_voice_first', 'Record your voice first'), true); if (tray.isLocked()) return; const release = tray.hold(); setBusy(true); const base = { text: text.trim(), moji: kind === 'mood' ? moji : undefined, bg, audience: aud, ...(aud === 'selected' ? { audienceIds: pickedIds } : {}), ...(hideIds.length ? { hideFrom: hideIds } : {}), ...(rules ? { hours: hours ?? statusH } : {}) }; (aud === 'selected' && !pickedIds.length ? Promise.reject(new Error('Pick at least one person')) : Promise.resolve()).then(async () => { if (kind === 'voice') return chat.postStatus({ kind: 'voice', ...base }, { uri: voiceClip!.uri, name: 'mood.m4a', mime: 'audio/mp4', size: 0 } as any); if (!media) return chat.postStatus({ kind: kind as any, ...base }); for (const it of tray.items) await chat.postStatus({ kind: it.file.kind === 'video' ? 'video' : 'photo', ...base, ...(snap && lensNow !== 'none' ? { lens: lensNow } : {}) }, { uri: it.file.uri, name: it.file.name, mime: it.file.mime, size: it.file.size }); }).then(() => { show(tray.items.length > 1 ? `${tray.items.length} Moods shared for ${hours ?? statusH}h` : `Mood shared for ${hours ?? statusH}h`); setMoodN(n => n + 1); setTimeout(() => navigation.goBack(), 600); }).catch(e => show(e.message, true)).finally(release).finally(() => setBusy(false)); };
  const photoOk = mediaOn && rules?.photo !== false, videoOk = mediaOn && rules?.video !== false, voiceOk = mediaOn && rules?.voice !== false;
  const ways = moodModes({ photo: photoOk, video: videoOk, voice: voiceOk, film: Platform.OS !== 'web' }); const at: SnapMode = way ?? (photoOk ? 'mood' : 'words'); const [gone, setGone] = useState(false);
  const toWay = (m: SnapMode) => { setWay(m); setGone(false); setKind(m === 'words' ? 'text' : m === 'voice' ? 'voice' : m === 'clip' ? 'video' : 'photo'); };
  const take = (f: PickedMedia[]) => { if (f.length && tray.add(f)) { setKind(f[0].kind === 'video' ? 'video' : 'photo'); setGone(false); } };
  if (snap && !all && !gone && !file && (at === 'mood' || at === 'clip')) return <View style={{ flex: 1 }}><SnapCamera navigation={navigation} live={false} noLenses modes={ways} mode={at} onMode={toWay} look={lens} onLook={(k, a) => { setLens(k); setPower(a ?? 1); }} onTaken={f => take([f])}
    onGallery={() => { pickMany('gallery', { allow: !photoOk ? 'videos' : !videoOk ? 'images' : 'all', max: 10 }).then(take).catch(e => show(e.message, true)); }} onClose={() => (navigation.canGoBack() ? navigation.goBack() : navigation.navigate('ChatMain'))} show={(m, k) => show(m, k === 'err')} />{toast}</View>;
  if (snap && !all) { const pic = !!file, words = !pic && kind !== 'voice', vid = file?.kind === 'video'; const seen = (k: string) => pic && !vid ? <><LookPic lens={k} source={{ uri: file!.uri }} style={StyleSheet.absoluteFill} resizeMode="cover" /><LensOverlay lens={k} live={false} /></> : null;
    const who: { key: string; label: string; icon: IconName }[] = [{ key: 'friends', label: audienceName('friends'), icon: 'users' }, { key: 'close', label: audienceName('close'), icon: 'heart' }, { key: 'public', label: audienceName('public'), icon: 'globe' }];
    const tools: SnapTool[] = [...(pic ? [{ key: 'looks', icon: 'palette' as IconName, label: $t('app.chat.screens.People.snap_filters', 'Filters'), on: looks, go: () => setLooks(x => !x) }] : []),
      ...(words ? [{ key: 'colour', icon: 'palette' as IconName, label: $t('app.chat.screens.People.snap_colour', 'Another colour'), go: () => setBg(b => BGS[(BGS.indexOf(b) + 1) % BGS.length]) }, { key: 'emoji', icon: 'smile' as IconName, label: $t('app.chat.screens.People.emoji', 'Emoji'), on: moods, go: () => { setMoods(x => !x); setKind(k => (k === 'mood' && moods ? 'text' : 'mood')); } }] : []),
      ...(pic && tray.items.length < 10 ? [{ key: 'add', icon: 'plus' as IconName, label: $t('app.chat.screens.People.snap_add', 'Add another photo or video'), go: () => { pickMany('gallery', { allow: !photoOk ? 'videos' : !videoOk ? 'images' : 'all', max: 10 - tray.items.length }).then(take).catch(e => show(e.message, true)); } }] : []),
      { key: 'all', icon: 'gear' as IconName, label: $t('app.chat.screens.People.snap_all', 'All settings'), go: () => { setLooks(false); setAll(true); setMore(true); } }];
    const leave = () => { for (const x of [...tray.items]) tray.remove(x.id); setVoiceClip(null); setText(''); setLooks(false); setMoods(false); setLens('none'); setKind('photo'); setWay(photoOk ? 'mood' : null); setGone(false); if (!photoOk) navigation.goBack(); };
    const stage = (_w: number, h: number) => pic ? (vid ? <VideoClip uri={file!.uri} lens={lensNow} h={h} fit="contain" once={false} /> : <SwipeLooks value={lens} onPick={(k, a) => { setLens(k); setPower(a ?? 1); }} peek={seen}><View style={{ width: '100%', height: h }}>{seen(lensNow)}</View></SwipeLooks>)
      : kind === 'voice' ? <View style={{ flex: 1, backgroundColor: '#1D1826', alignItems: 'center', justifyContent: 'center', padding: S.xl, gap: S.lg }}>{voiceClip ? <><VoicePlayer uri={voiceClip.uri} me durationSec={voiceClip.durationSec} /><CBtn small kind="ghost" title={$t("app.chat.screens.People.record_again", "Record again")} onPress={() => setVoiceClip(null)} /></>
        : <Pressable accessibilityRole="button" accessibilityLabel={rec.on ? $t('app.chat.screens.People.snap_stop', 'Stop recording') : $t('app.chat.screens.People.snap_record', 'Record your voice')} onPress={() => (rec.on ? rec.stop(true) : rec.start())} style={{ alignItems: 'center', gap: S.md }}><View style={{ width: 96, height: 96, borderRadius: 48, backgroundColor: rec.on ? '#E5484D' : '#fff', alignItems: 'center', justifyContent: 'center' }}><Icon name={rec.on ? 'close' : 'mic'} size={38} color={rec.on ? '#fff' : '#0E0B14'} /></View><Text style={{ color: '#fff', fontWeight: '800', fontSize: vfs(17) }}>{rec.on ? $t('app.chat.screens.People.snap_tap_stop', 'Tap to stop, up to 60 seconds') : $t('app.chat.screens.People.snap_tap_record', 'Tap to record')}</Text></Pressable>}</View>
      : <Pressable accessibilityRole="button" accessibilityLabel={$t('app.chat.screens.People.snap_colour', 'Another colour')} onPress={() => setBg(b => BGS[(BGS.indexOf(b) + 1) % BGS.length])} style={{ flex: 1, backgroundColor: bg, alignItems: 'center', justifyContent: 'center', padding: S.xl, gap: S.lg }}>{kind === 'mood' ? <BubbleMoji id={moji} size={140} /> : null}<Text style={{ color: inkOn(bg), fontWeight: '800', fontSize: vfs(30), textAlign: 'center' }}>{text || (kind === 'mood' ? '' : $t("app.chat.screens.People.type_something", "Type something"))}</Text></Pressable>;
    return <View style={{ flex: 1 }}><SnapReview key={file?.uri ?? kind} pic={file ? { w: file.width, h: file.height } : undefined} stage={stage} tools={tools} text={text} onText={setText} max={words ? 200 : 300} hint={words ? $t("app.chat.screens.People.type_something", "Type something") : $t("app.chat.screens.People.add_a_caption_optional", "Add a caption (optional)")}
      who={who} whoAt={aud} onWho={setAud} whoElse={aud === 'selected' ? `${audienceName('selected')}${pickedIds.length ? ` (${pickedIds.length})` : ''}` : aud === 'ghost' ? $t("app.chat.screens.People.ghost", "Only while we’re both online") : hideIds.length ? $t('app.chat.screens.People.snap_hidden', 'Hidden from {n}').replace('{n}', String(hideIds.length)) : null}
      busy={busy} progress={null} share={$t("app.chat.screens.People.share", "Share")} onShare={share} onDrop={leave} onMore={() => { setAll(true); setMore(true); }} more={tray.items.length > 1 ? $t('app.chat.screens.People.snap_many', '{n} photos and videos').replace('{n}', String(tray.items.length)) : null}
      panel={looks && pic ? <LookPicker dark uri={vid ? null : file!.uri} kind={vid ? 'video' : 'photo'} value={lens} onPick={(k, a) => { setLens(k); setPower(a ?? 1); }} strength={power} onStrength={setPower} /> : moods && words ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingHorizontal: S.md }}>{BUBBLEMOJI.slice(0, 40).map(x => <Pressable key={x.id} accessibilityRole="button" accessibilityLabel={x.name} accessibilityState={{ selected: moji === x.id }} onPress={() => setMoji(x.id)} style={{ width: 56, height: 56, borderRadius: R.md, alignItems: 'center', justifyContent: 'center', backgroundColor: moji === x.id ? 'rgba(255,255,255,.3)' : 'transparent' }}><BubbleMoji id={x.id} size={40} /></Pressable>)}</ScrollView> : null} />{toast}</View>; }
  return (
    <View style={{ flex: 1 }}><CScreen>
      {snap ? <CBtn small kind="ghost" icon="back" title={$t('app.chat.screens.People.snap_back', 'Back to the full screen')} style={{ alignSelf: 'flex-start', marginBottom: S.sm }} onPress={() => setAll(false)} /> : null}
      <CHeader title={$t("app.chat.screens.People.new_mood", "New Mood")} sub={simple ? undefined : `${statusH} hours · you choose who sees it`} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}><CChip label={simple ? $t("app.chat.screens.People.words", "Words") : $t("app.chat.screens.People.text_mood", "Text Mood")} icon="edit" active={kind === 'text'} onPress={() => setKind('text')} />{!simple || more || kind === 'mood' ? <CChip label={simple ? $t("app.chat.screens.People.emoji", "Emoji") : $t("app.chat.screens.People.emoji_mood", "Emoji Mood")} icon="spark" active={kind === 'mood'} onPress={() => setKind('mood')} /> : null}{mediaOn && rules?.voice !== false ? <CChip label={simple ? $t("app.chat.screens.People.voice", "Voice") : $t("app.chat.screens.People.voice_mood", "Voice Mood")} icon="mic" active={kind === 'voice'} onPress={() => setKind('voice')} /> : null}{mediaOn && (rules?.photo !== false || rules?.video !== false) ? <CChip label={simple ? $t("app.chat.screens.People.photo_or_video", "Photo or video") : $t("app.chat.screens.People.photo_video", "Photo / Video")} icon="camera" active={kind === 'photo' || kind === 'video'} onPress={() => setKind(file?.kind === 'video' ? 'video' : 'photo')} /> : null}</View>
      {handOn ? <CBtn small kind="ghost" icon="edit" title={$t('app.chat.MoodByHand.open', 'Make it by hand')} style={{ marginBottom: S.md, alignSelf: 'flex-start' }} onPress={() => setHand(true)} /> : null}
      <MoodByHand open={hand} onDone={p => { setHand(false); if (!p) return; if (tray.add([{ ...p, size: p.size ?? 0, kind: 'image' } as PickedMedia])) setKind('photo'); else show($t('app.chat.MoodByHand.busy', 'Your Mood is being shared. Try again after that.'), true); }} />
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
      {kind === 'text' ? <TalkCardButton onText={t => setText(x => (x ? x + ' ' : '') + t)} /> : null}
      <Mo motionKey="glow.r72_blinks_stories_bg_colour_cycle" trigger={bg}><View style={[s.preview, { backgroundColor: bg }]}>{kind === 'mood' ? <BubbleMoji id={moji} size={120} /> : <Text style={{ color: inkOn(bg), fontWeight: '700', fontSize: vfs(24), textAlign: 'center' }}>{text || (simple ? $t("app.chat.screens.People.type_something", "Type something") : 'Type your Vibe…')}</Text>}</View></Mo>
      <View style={{ flexDirection: 'row', gap: S.sm, marginVertical: S.md }}>{BGS.map(b => <Pressable key={b} accessibilityRole="button" accessibilityState={{ selected: bg === b }} onPress={() => setBg(b)} accessibilityLabel={`${$t("app.lib.colourName.background", "Background colour")}: ${colourName(b)}`} hitSlop={4} style={{ width: 36, height: 36, borderRadius: 12, backgroundColor: b, borderWidth: bg === b ? 3 : 0, borderColor: CC.sun }} />)}</View>
      {kind === 'text' ? <CInput value={text} onChangeText={setText} placeholder={simple ? $t("app.chat.screens.People.type_something", "Type something") : $t("app.chat.screens.People.what_s_the_vibe", "What's the vibe?")} multiline maxLength={200} /> : (<>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6 }}>{BUBBLE_CATEGORIES.map(c => <CChip key={c} label={c} active={cat === c} onPress={() => setCat(c)} />)}</ScrollView>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 10 }}>{BUBBLEMOJI.filter(b => b.category === cat).slice(0, 30).map(b => <Pressable key={b.id} accessibilityRole="button" accessibilityState={{ selected: moji === b.id }} onPress={() => setMoji(b.id)} style={[s.moji, moji === b.id && { borderColor: CC.teal }]} accessibilityLabel={b.name}><BubbleMoji id={b.id} size={36} /></Pressable>)}</View>
      </>)}
      </>)}
      {simple ? <Text accessibilityRole="header" style={[ct.h3, { marginTop: S.md, marginBottom: S.sm }]}>{$t("app.chat.screens.People.who_sees_it", "Who can see it")}</Text> : <Text style={[ct.tiny, { marginBottom: S.sm }]}>{$t("app.chat.screens.People.who_can_see_it", "WHO CAN SEE IT")}</Text>}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}>{[['close', audienceName('close'), 'shield'], ['friends', audienceName('friends'), 'friends'], ['public', audienceName('public'), 'globe'], ...(ghostOn && (!simple || more || aud === 'ghost') ? [['ghost', $t("app.chat.screens.People.ghost", "Only while we’re both online"), 'eye']] : []), ...(circleOn ? [['selected', `${simple ? audienceName('selected') : 'Only…'}${pickedIds.length ? ` (${pickedIds.length})` : ''}`, 'user']] : [])].map(([k, l, i]) => <CChip key={k} label={l} icon={i as any} active={aud === k} onPress={() => { setAud(k); if (k === 'selected') setPicker('only'); }} />)}
        {circleOn && (!simple || more || hideIds.length) ? <CChip label={`Hide from${hideIds.length ? ` (${hideIds.length})` : '…'}`} icon="eye" active={!!hideIds.length} onPress={() => setPicker('hide')} /> : null}</View>
      {picker ? <CCard style={{ marginBottom: S.md }}>
        <Text style={[ct.h3, { marginBottom: 6 }]}>{picker === 'only' ? 'Only these people see it' : 'Hide this Mood from'}</Text>
        {squad.length ? squad.map(f => { const list = picker === 'only' ? pickedIds : hideIds; const on = list.includes(f.id); const set = picker === 'only' ? setPickedIds : setHideIds;
          return <Pressable key={f.id} onPress={() => set(on ? list.filter(x => x !== f.id) : [...list, f.id])} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: S.sm }} accessibilityRole="checkbox" accessibilityState={{ checked: on }}>
            <CAvatar name={f.name} h={f.hue ?? 190} size={32} /><Text style={[ct.h3, { flex: 1, fontSize: vfs(15) }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{f.name}</Text>
            <View style={{ width: 22, height: 22, borderRadius: 7, borderWidth: 2, borderColor: on ? CC.teal : CC.line, backgroundColor: on ? CC.teal : 'transparent', alignItems: 'center', justifyContent: 'center' }}>{on ? <ChatIcon name="check" size={14} color={inkOn(CC.teal)} /> : null}</View>
          </Pressable>; }) : <PartEnd part="friends" none={<Text style={ct.small}>{$t("app.chat.screens.People.add_friends_to_your_squad_first", "Add friends to your Squad first.")}</Text>} />}
        <CBtn small kind="ghost" title={$t("app.chat.screens.People.done", "Done")} style={{ marginTop: S.sm }} onPress={() => setPicker(null)} />
      </CCard> : null}
      {simple ? <CCard style={{ marginBottom: S.md }}><CRow icon="more" title={more ? $t("app.chat.screens.People.fewer_choices", "Fewer choices") : $t("app.chat.screens.People.more_choices", "More choices")} sub={sayWith($t('app.chat.screens.People.goes_away_x', "Goes away after {x} hours"), hours ?? statusH)} onPress={() => setMore(!more)} /></CCard> : null}
      {simple && !more ? null : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: S.sm }}>{[...new Set([1, 6, 12, 24, 48, 72, ...(hours ? [hours] : [])])].sort((a, b) => a - b).filter(h => h <= statusH).map(h => <CChip key={h} label={h === statusH ? `${h} h (default)` : `${h} h`} active={(hours ?? statusH) === h} onPress={() => setHours(h === statusH ? null : h)} />)}</View>}
      <Fx on={moMood} kind="pop" changesOnly trigger={moodN}><CBtn title={simple ? $t("app.chat.screens.People.share", "Share") : $t("app.chat.screens.People.share_mood", "Share Mood")} icon="send" onPress={share} /></Fx>
    </CScreen>{toast}</View>
  );
}
const people = (n: number) => `${n} ${n === 1 ? $t("app.chat.screens.People.member_one", "member") : $t("app.chat.screens.People.members_word", "members")}`;
/** L196 paid Hood: a 402 names the owner's tier; open the owner's profile, where the tier is joined (and paid, on the server). */
export const paidHood = (e: any, navigation: any, show: (m: string, err?: boolean) => void) => {
  const d = e?.status === 402 ? e?.body?.detail : null; show(e.message, true);
  if (d?.creatorId) navigation.navigate('CreatorProfile', { id: d.creatorId });
};

export function Towns({ navigation }: any) {
  const s = useStyles(make_s, 'chat.People.s');
  const st = useChatParts('towns'); const known = usePart('towns'); const tr = useT(); const [code, setCode] = useState<Record<string, string>>({}); const { toast, show } = useCToast();
  const hoodsNetOn = useOutbox(s => s.online); const [rulesFor, setRulesFor] = useState<string | null>(null);      // every hook before the first return
  const pubOn = useConfig(x => publicGroupsOn(x.cfg.features));   // R44 #2 (OFF)
  const moHoods = useMotion('hush.hoods_groups'); const moJoin = useMotion('hush.join_group'); const [joinN, setJoinN] = useState(0); const area = useSwitch('areaScreens'), look = useSwitch('loopLook'); const [view, setView] = useState<ClubView>('all'); const only = look && view === 'mine';
  if (!online()) return <SignInNeeded navigation={navigation} />;
  const mine = st.towns.filter(t => t.role); const discover = st.towns.filter(t => !t.role);
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CTop title={isSimple() ? $t("app.chat.screens.People.local_groups", "Local groups") : tr('nav.Towns', 'Hoods')} right={<View style={{ flexDirection: 'row', gap: 6 }}><CIconBtn name="speaker" label={$t("app.chat.screens.People.channels", "Channels")} onPress={() => navigation.navigate('Channels')} /><CIconBtn name="plus" label={isSimple() ? $t("app.chat.screens.People.start_group", "Start a local group") : $t("app.chat.screens.People.start_a_hood", "Start a Hood")} onPress={() => navigation.navigate('CreateTown')} /></View>} />
      <OfflineNote what="Local groups" />
      <ClubTabs view={view} onView={setView} navigation={navigation} />
      <CampusBuzz navigation={navigation} show={show} />
      {pubOn ? <CRow icon="chats" title={$t("app.chat.screens.People.public_group_chats", "Public group chats")} sub={`Group chats anyone can find · a local group is a ${LABEL_HOOD.split(' ')[1].replace(/[()]/g, '')}`} onPress={() => navigation.navigate('PublicGroups')} /> : null}
      <Fx on={moJoin} kind="pop" changesOnly trigger={joinN}><Text style={[ct.tiny, { marginBottom: S.sm }]}>{isSimple() ? $t("app.chat.screens.People.your_groups", "Your groups ·") : $t("app.chat.screens.People.your_hoods", "Your Hoods ·")} {known.got || mine.length ? mine.length : '–'}</Text></Fx>
      <Fx on={moHoods} kind="rise" changesOnly trigger={mine.length}>{look ? mine.map(t => <ClubCard key={t.id} name={t.name} about={t.about} line={`${people(t.members)} · ${t.role}`} onPress={() => navigation.navigate('TownRoom', { id: t.id })} />) : area ? mine.map(t => <PrintCard key={t.id} who={t.name} title={t.name} line={`${people(t.members)} · ${t.role}`} onPress={() => navigation.navigate('TownRoom', { id: t.id })} />) : mine.map(t => (
        <CCard key={t.id} onPress={() => navigation.navigate('TownRoom', { id: t.id })} style={{ marginBottom: S.sm, flexDirection: 'row', alignItems: 'center', gap: S.md }}>
          <LinearGradient colors={[hue(t.hue, 70, 55), hue(t.hue + 50, 70, 40)]} style={s.townIcon}><ChatIcon name="towns" color="#fff" fill="rgba(255,255,255,.3)" /></LinearGradient>
          <View style={{ flex: 1 }}><Text style={ct.h3}>{t.name}</Text><Text style={ct.small}>{isSimple() ? (t.open ? $t("app.chat.screens.People.open_group", "Open group") : $t("app.chat.screens.People.secret_group", "Secret group")) : t.open ? 'Open local group' : 'Secret local group'} · {people(t.members)} · {t.role}</Text></View>
          {t.role === 'owner' ? <ChatIcon name="crown" size={18} color="#C98A00" /> : null}
        </CCard>))}</Fx>
      {only ? null : <>
      <Text style={[ct.tiny, { marginVertical: S.sm }]}>{$t("app.chat.screens.People.discover", "Discover")}</Text>
      <FindGroups navigation={navigation} show={show} />
      {!discover.length ? <PartEnd part="towns" none={<Text style={ct.small}>{hoodsNetOn ? (isSimple() ? $t("app.chat.screens.People.no_new_groups", "No new groups right now.") : 'No new local groups to discover right now.') : 'Discover loads when you’re back online.'}</Text>} /> : null}
      {discover.map(t => { const inside = <>
          {look ? null : <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}>
            <LinearGradient colors={[hue(t.hue, 70, 55), hue(t.hue + 50, 70, 40)]} style={s.townIcon}><ChatIcon name={t.open ? 'towns' : 'lock'} color="#fff" fill="rgba(255,255,255,.3)" /></LinearGradient>
            <View style={{ flex: 1 }}><Text style={ct.h3}>{t.name}</Text><Text style={ct.small}>{t.about || (t.open ? (isSimple() ? $t("app.chat.screens.People.open_group", "Open group") : 'Open local group') : 'Invite only')} · {people(t.members)}</Text></View>
          </View>}
          {t.rules && rulesFor === t.id ? <Mo motionKey="glow.r72_squad_moods_hoods_town_card_unfold" now><View style={{ marginTop: 10, padding: S.md, borderRadius: 14, backgroundColor: CC.bg }}>
            <Text style={[ct.tiny, { marginBottom: 6 }]}>{isSimple() ? $t("app.chat.screens.People.group_rules", "Group rules") : $t("app.chat.screens.People.hood_rules", "HOOD RULES")}</Text><Text style={{ color: CC.ink, lineHeight: 20 }}>{t.rules}</Text>
            <CBtn small title={t.approval ? 'I accept · request to join' : 'I accept · join'} style={{ marginTop: 10 }} onPress={() => { setRulesFor(null); chat.joinTown(t.id, code[t.id], true).then((r: any) => { show(r?.requested ? `Request sent to ${t.name}'s moderators` : `Joined ${t.name}`); if (!r?.requested) setJoinN(n => n + 1); }).catch(e => paidHood(e, navigation, show)); }} />
          </View></Mo> : null}
          {t.requested ? <Text style={[ct.small, { marginTop: 10 }]}>{$t("app.chat.screens.People.request_sent_waiting_for_a_moderator", "Request sent · waiting for a moderator")}</Text>
          : t.open ? <CBtn small title={t.approval ? 'Request to join' : 'Join'} icon="plus" style={{ marginTop: 10 }} onPress={() => t.rules ? setRulesFor(t.id) : chat.joinTown(t.id).then((r: any) => { show(r?.requested ? `Request sent to ${t.name}'s moderators` : `Joined ${t.name}`); if (!r?.requested) setJoinN(n => n + 1); }).catch(e => paidHood(e, navigation, show))} />
            : <FieldRow style={{ gap: S.sm, marginTop: 10 }}><View style={{ flex: 1 }}><CInput placeholder={$t("app.chat.screens.People.invite_code", "Invite code")} value={code[t.id] ?? ''} onChangeText={v => setCode({ ...code, [t.id]: v })} autoCapitalize="characters" /></View><CBtn small title={$t("app.chat.screens.People.join", "Join")} onPress={() => chat.joinTown(t.id, code[t.id]).then(() => { show($t('app.chat.screens.People.joined', 'Joined')); setJoinN(n => n + 1); }).catch(e => show(e.message, true))} /></FieldRow>}
        </>; return look ? <ClubCard key={t.id} name={t.name} about={t.about} line={`${t.open ? $t("app.chat.screens.People.open_group", "Open group") : $t("app.chat.screens.People.secret_group", "Secret group")} · ${people(t.members)}`}>{inside}</ClubCard> : <CCard key={t.id} style={{ marginBottom: S.sm }}>{inside}</CCard>; })}
      </>}
    </CScreen>{toast}</View>
  );
}
export function CreateTown({ navigation }: any) {
  const [name, setName] = useState(''); const [about, setAbout] = useState(''); const [open, setOpen] = useState(true); const { toast, show } = useCToast();
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={isSimple() ? $t("app.chat.screens.People.start_group", "Start a local group") : $t("app.chat.screens.People.start_a_hood", "Start a Hood")} sub={$t("app.chat.screens.People.your_community_your_rules", "Your community, your rules")} />
      <CInput label={isSimple() ? $t("app.chat.screens.People.group_name", "Group name") : $t("app.chat.screens.People.hood_name", "Hood name")} value={name} onChangeText={setName} placeholder={$t("app.chat.screens.People.coimbatore_creators", "Coimbatore Creators")} />
      <CInput label={$t("app.chat.screens.People.about", "About")} value={about} onChangeText={setAbout} placeholder={isSimple() ? $t("app.chat.screens.People.group_for", "What is this group for?") : $t("app.chat.screens.People.what_s_this_town_for", "What's this Hood for?")} multiline />
      <CCard><CRow icon={open ? 'globe' : 'lock'} title={isSimple() ? (open ? $t("app.chat.screens.People.open_group", "Open group") : $t("app.chat.screens.People.secret_group", "Secret group")) : open ? 'Open local group' : 'Secret local group'} sub={open ? 'Anyone can find & join' : 'Join only with an invite code'} right={<CToggle value={open} onChange={setOpen} label={$t("app.chat.screens.People.open_town", "Open town")} />} /></CCard>
      <CBtn title={isSimple() ? $t("app.chat.screens.People.start_group", "Start a local group") : $t("app.chat.screens.People.start_hood", "Start Hood")} icon="towns" style={{ marginTop: S.lg }} onPress={() => { if (name.trim().length < 3) return show($t('app.chat.screens.People.name_needs_3_characters', 'Name needs 3+ characters'), true); chat.createTown(name.trim(), open, about.trim()).then(t => navigation.replace('TownRoom', { id: t.id })).catch(e => show(e.message, true)); }} />
    </CScreen>{toast}</View>
  );
}
export function TownRoom({ route, navigation }: any) {
  const id = route?.params?.id; const st = useChatParts('towns', 'townMsgs'); const t = st.towns.find(x => x.id === id); const [ch, setCh] = useState<string | null>(null); const [txt, setTxt] = useState(''); const [board, setBoard] = useState(''); const [newCh, setNewCh] = useState('');
  const simple = useSimple();   // simple version: one name on the whole page, Local group
  const [perms, loadPerms] = useHoodPerms(id, !!t?.role);   // who may post and invite here
  const { toast, show } = useCToast(); const watchOn = useFeature('hoodWatch'); const boardOn = useConfig(x => (x.cfg.features as any).townBoard === true);
  const [no, setNo] = useState<string | null>(null); const [shut, setShut] = useState(false); const code: string | undefined = route?.params?.code || undefined;
  const open = () => { setNo(null); setShut(false); if (!useChat.getState().towns.some(x => x.id === id)) chat.ensure();   // the town is already in the store: no full reload (call budget)
    chat.town(id).then(tt => setCh(c => c ?? tt.channels[0]?.id ?? null)).catch(e => { setShut(e?.status === 404); setNo(e?.message || 'Could not load'); }); }; useEffect(open, [id]);
  useEffect(() => { if (!ch) return; chat.townMsgs(id, ch).catch(() => {}); const i = setInterval(() => { if (AppState.currentState !== 'background') chat.townMsgs(id, ch).catch(() => {}); }, 5000); return () => clearInterval(i); }, [ch]);
  if (!t && shut) return <View style={{ flex: 1 }}><TownJoin id={id} code={code} show={show} onIn={open} />{toast}</View>;
  if (!t) return <CScreen><CHeader title={$t("app.chat.screens.People.town", "Town")} />{no ? <><Text style={ct.small} accessibilityRole="alert">{no}</Text><CBtn small kind="ghost" title={$t("app.components.UI.try_again", "Try again")} onPress={open} /></> : <Text style={ct.small}>{$t("app.chat.screens.People.loading", "Loading…")}</Text>}</CScreen>;
  const admin = t.role === 'owner' || t.role === 'admin'; const isMod = admin || t.role === 'moderator'; const msgs = ch ? st.townMsgs[`${id}/${ch}`] ?? [] : [];
  const endCode = async () => {
    if (!await confirm({ title: $t("app.chat.screens.People.end_code_ask", "End this invite code?"), message: $t("app.chat.screens.People.end_code_why", "Nobody can join with it any more. You can make a new one at any time."), ok: $t("app.chat.screens.People.end_code", "End this code"), destructive: true })) return;
    call('POST', `/towns/${id}/invite`, { revoke: true }).then(() => chat.town(id)).then(() => show($t("app.chat.screens.People.code_ended", "The code has ended"))).catch((e: any) => show(e?.status ? e.message : $t("app.chat.screens.People.code_unsure", "We couldn’t confirm that the code was ended. It may still work: please try again."), true));
  };
  return (
    <View style={{ flex: 1 }}><CScreen>
      <Mo motionKey="glow.r72_squad_moods_hoods_member_join_bubble" trigger={t.members}><CHeader title={t.name} sub={simple ? `${t.open ? $t("app.chat.screens.People.open_group", "Open group") : $t("app.chat.screens.People.secret_group", "Secret group")} · ${people(t.members)}${t.role ? ` · ${t.role === 'owner' ? $t("app.chat.screens.People.you_own_it", "you own it") : t.role === 'member' ? $t("app.chat.screens.People.you_are_a_member", "you are a member") : $t("app.chat.screens.People.you_help_run_it", "you help run it")}` : ''}` : `${t.open ? 'Open' : 'Secret'} local group · ${people(t.members)} · ${t.role === 'owner' ? 'you are the owner' : `you are ${/^[aeiou]/i.test(t.role ?? 'visitor') ? 'an' : 'a'} ${t.role ?? 'visitor'}`}`} /></Mo>
      <ClubTop name={t.name} about={t.about} />
      {t.role ? <HoodIdentity id={id} admin={admin} show={show} /> : null}
      <TownCover tid={id} role={t.role} show={show} />
      {t.role ? null : <TownJoin id={id} code={code} town={t} show={show} onIn={open} />}
      <HoodSponsor tid={id} show={show} />
      {t.role ? <><GroupWelcome tid={id} /><SparkCard tid={id} role={t.role} show={show} navigation={navigation} /><GroupLibrary tid={id} role={t.role} show={show} /></> : null}
      {boardOn && t.role ? <TownBoardCard tid={id} role={t.role} show={show} /> : null}
      {!(boardOn && t.role) && (t.board.length || admin) ? (
        <CCard style={{ marginBottom: S.md, backgroundColor: CC.sunSoft, borderColor: CC.sun }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6, marginBottom: 6 }}><ChatIcon name="board" size={18} color="#C98A00" /><Text style={ct.h3}>{simple ? $t("app.chat.screens.People.board", "Board") : $t("app.chat.screens.People.hood_board", "Hood Board")}</Text></View>
          {t.board.map(b => <View key={b.id} style={{ flexDirection: 'row', alignItems: 'flex-start', gap: S.sm, marginBottom: S.xs }}><Text style={{ fontWeight: '600', flex: 1, color: CC.ink }}>• {b.text}</Text>
            {isMod ? <Pressable accessibilityRole="button" onPress={() => call('DELETE', `/towns/${id}/board/${b.id}`).then(() => { show($t('app.chat.screens.People.board_post_removed', 'Board post removed')); chat.town(id).catch(() => {}); }).catch(e => show(e.message, true))} hitSlop={{ top: 14, bottom: 14, left: 4, right: 4 }} accessibilityLabel={$t("app.chat.screens.People.remove_board_post", "Remove board post")}><ChatIcon name="close" size={14} color={CC.inkSoft} /></Pressable> : null}</View>)}
          {admin ? <FieldRow style={{ gap: S.sm, marginTop: 6 }}><View style={{ flex: 1 }}><CInput placeholder={$t("app.chat.screens.People.post_an_announcement", "Post an announcement")} value={board} onChangeText={setBoard} /></View><CBtn small title={$t("app.chat.screens.People.post", "Post")} kind="ink" disabled={!board.trim()} onPress={() => board.trim() && chat.townBoard(id, board.trim()).then(() => setBoard('')).catch(e => show(e.message, true))} /></FieldRow> : null}
        </CCard>) : null}
      {t.role ? <TownGroups tid={id} show={show} navigation={navigation} /> : null}
      <HoodEventsRow id={id} navigation={navigation} />
      {!admin ? <CBtn small kind="ghost" style={{ marginBottom: S.md }} title={simple ? $t("app.chat.screens.People.report_group", "Report this group") : $t("app.chat.screens.People.report_hood", "Report this Hood")} onPress={() => call('POST', '/reports', { target: `town:${id}`, reason: 'Reported Hood' }).then(() => show(simple ? $t("app.chat.screens.People.group_reported", "Thanks. Our team will look at this group.") : $t("app.chat.screens.People.hood_reported", "Thanks. Our team will look at this Hood."))).catch(e => show(e.message, true))} /> : null}{/* roadmap M83: report a community, through the one report queue */}
      {t.role ? <TownRadar tid={id} navigation={navigation} /> : null}
      {t.role ? <TownPollsCard tid={id} role={t.role} show={show} /> : null}
      {t.role ? <TownMediaTab tid={id} role={t.role} show={show} /> : null}
      {t.role ? <TownFilesCard tid={id} role={t.role} show={show} /> : null}
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm }} style={{ marginBottom: S.md }}>{t.channels.map(c => <CChip key={c.id} label={c.name} icon="hash" active={ch === c.id} onPress={() => setCh(c.id)} />)}</ScrollView>
      {msgs.map(m => { const by = typeof m.from === 'string' ? { name: 'You', hue: 180 } : m.from; return (
        <Pressable accessibilityRole="button" key={m.id} onLongPress={isMod ? () => call('DELETE', `/towns/${id}/messages/${m.id}`).then(() => { show($t('app.chat.screens.People.message_removed', 'Message removed')); chat.townMsgs(id, ch!).catch(() => {}); }).catch(e => show(e.message, true)) : undefined} delayLongPress={450} accessibilityHint={isMod ? 'Long-press to remove' : undefined}>
        <View style={{ flexDirection: 'row', gap: 10, marginBottom: 10 }}><CAvatar name={by.name} h={by.hue} size={34} /><View style={{ flex: 1 }}><Text style={{ fontWeight: '700', color: CC.ink }}>{by.name} <Text style={ct.small}>{when(m.at)}</Text></Text><Text style={{ fontWeight: '500', marginTop: 2, color: CC.ink }}>{m.text}</Text></View><ReportFlag id={`hoodmsg:${m.id}`} mine={typeof m.from === 'string'} /></View></Pressable>); })}
      {!msgs.length ? <Text style={ct.small}>{$t("app.chat.screens.People.no_messages_in_this_channel_yet", "No messages in this channel yet.")}</Text> : null}
      {t.role && perms?.canPost === false ? <Text style={[ct.small, { marginTop: 10 }]}>{$t('app.chat.screens.People.only_picked_post', 'Only the admins and people they pick can post here.')}</Text> : t.role ? <FieldRow style={{ gap: S.sm, marginTop: 10 }}><View style={{ flex: 1 }}><CInput placeholder={`Message #${t.channels.find(c => c.id === ch)?.name ?? ''}`} value={txt} onChangeText={setTxt} /></View><CBtn title={$t("app.chat.screens.People.send", "Send")} icon="send" onPress={() => ch && txt.trim() && chat.townSend(id, ch, txt.trim()).then(() => setTxt('')).catch(e => show(e.message, true))} /></FieldRow> : null}
      {admin ? (
        <CCard style={{ marginTop: 14 }}>
          <Text style={ct.h3}>{simple ? $t("app.chat.screens.People.admin_tools", "Tools for admins") : $t("app.chat.screens.People.hood_guard_admin_tools", "Hood Guard · admin tools")}</Text>
          {watchOn ? <HoodRules tid={id} t={t} show={show} /> : null}
          <HoodPermsCard tid={id} p={perms} reload={loadPerms} show={show} />
          {t.role === 'owner' ? <HoodPaid tid={id} show={show} /> : null}
          {require('../../lib/config').feature('regionalCommunities') ? <CRow icon="pin" title={simple ? $t("app.chat.screens.People.group_region", "Where this group is") : $t("app.chat.screens.People.hood_region", "Hood region")} sub={simple ? $t("app.chat.screens.People.group_region_why", "Pick a state so people nearby can find it") : $t("app.chat.screens.People.tag_a_state_so_people_nearby_can_find_th", "Tag a state so people nearby can find this Hood")} right={<CBtn small kind="ghost" title={$t("app.chat.screens.People.set", "Set")} onPress={() => navigation.navigate('RegionalHoods', { townId: id })} />} /> : null}
          <InviteFriends tid={id} show={show} /><GroupTopics tid={id} name={t.name} show={show} />
          <CRow icon="link" title={t.invite ? `Invite code: ${t.invite}` : 'No invite code yet'} sub={$t("app.chat.screens.People.rotating_revokes_the_old_code", "Rotating revokes the old code")} right={<CBtn small kind="ghost" title={t.invite ? 'Rotate' : 'Create'} onPress={() => chat.townInvite(id).then(() => show($t('app.chat.screens.People.invite_code_updated', 'Invite code updated'))).catch(e => show(e.message, true))} />} />
          {t.invite ? <CBtn small kind="ghost" title={$t("app.chat.screens.People.end_code", "End this code")} onPress={endCode} /> : null}
          <FieldRow><View style={{ flex: 1 }}><CInput placeholder={$t("app.chat.screens.People.new_topic_room_name", "New topic room name")} value={newCh} onChangeText={setNewCh} /></View><CBtn small title={$t("app.chat.screens.People.add_room", "Add room")} kind="ink" disabled={!newCh.trim()} onPress={() => newCh.trim() && chat.townChannel(id, newCh.trim()).then(() => setNewCh('')).catch(e => show(e.message, true))} /></FieldRow>
        </CCard>) : null}
      {t.role && t.role !== 'owner' ? <CBtn kind="ghost" title={simple ? $t("app.chat.screens.People.leave_group", "Leave group") : $t("app.chat.screens.People.leave_hood", "Leave Hood")} icon="close" style={{ marginTop: S.md }} onPress={() => chat.leaveTown(id).then(() => show($t("app.chat.screens.People.left_group", "You left the group"))).catch(e => show(e.message, true))} /> : null}
      {watchOn && isMod && (t.pending ?? 0) > 0 ? <HoodRequests tid={id} show={show} /> : null}
      {!admin && perms?.canInvite ? <CCard style={{ marginTop: 14 }}><InviteFriends tid={id} show={show} member /></CCard> : null}
      {t.role ? <HoodMembers tid={id} myRole={t.role} show={show} perms={perms} reloadPerms={loadPerms} /> : null}
    </CScreen>{toast}</View>
  );
}
const RANK: Record<string, number> = { member: 0, moderator: 1, admin: 2, owner: 3 };
/** Hood Watch: house rules + "approve new members" switch (admins/owner). */
function HoodRules({ tid, t, show }: { tid: string; t: Town; show: (m: string, err?: boolean) => void }) {
  const [name, setName] = useState(t.name), [about, setAbout] = useState(t.about ?? ''); const [rules, setRules] = useState(t.rules ?? ''); const [approval, setApproval] = useState(!!t.approval);
  const save = (patch: any) => call('PATCH', `/towns/${tid}/settings`, patch).then(() => { show(isSimple() ? $t("app.chat.screens.People.group_saved", "Group saved") : 'Local group settings saved'); chat.town(tid).catch(() => {}); }).catch(e => show(e.message, true));
  return (<View style={{ marginVertical: S.sm }}>
    <CRow icon="shield" title={$t("app.chat.screens.People.approve_new_members", "Approve new members")} sub={$t("app.chat.screens.People.join_requests_wait_for_a_moderator", "Join requests wait for a moderator")} right={<CToggle value={approval} onChange={v => { setApproval(v); save({ approval: v }); }} label={$t("app.chat.screens.People.approve_new_members", "Approve new members")} />} />
    <CInput label={$t("app.chat.screens.People.house_rules_members_accept_these_to_join", "House rules (members accept these to join)")} value={rules} onChangeText={setRules} multiline maxLength={2000} placeholder={$t("app.chat.screens.People.be_kind_no_spam_stay_on_topic", "Be kind. No spam. Stay on topic.")} />
    <CBtn small kind="ink" title={$t("app.chat.screens.People.save_rules", "Save rules")} onPress={() => save({ rules })} />
    <View style={{ height: S.md }} /><CInput label={isSimple() ? $t("app.chat.screens.People.group_name", "Group name") : $t("app.chat.screens.People.hood_name", "Hood name")} value={name} onChangeText={setName} maxLength={60} /><CInput label={$t("app.chat.screens.People.hood_about", "About")} value={about} onChangeText={setAbout} multiline maxLength={500} />
    <CBtn small kind="ink" title={$t("app.chat.screens.People.save_name", "Save name and about")} onPress={() => save({ name, about })} />
  </View>);
}
/** L196 paid Hood (features.paidHoods; the server says on/off): the owner picks one of their own tiers, or Free. Prices are the tier's, inside the admin's limits. */
function HoodPaid({ tid, show }: { tid: string; show: (m: string, err?: boolean) => void }) {
  const [st, setSt] = useState<any>(null); const [tiers, setTiers] = useState<any[]>([]);
  useEffect(() => { call<any>('GET', `/towns/${tid}/paid`).then(r => { setSt(r); if (r?.on) call<any[]>('GET', '/me/earn/tiers').then(x => setTiers((x ?? []).filter(y => y.active))).catch(() => {}); }).catch(() => {}); }, [tid]);
  if (!st?.on) return null;
  const pick = (tierId: string | null) => call<any>('PUT', `/towns/${tid}/paid`, { tierId }).then(r => { setSt(r); show(tierId ? $t('app.chat.People.paid_set', 'Only members of this tier can join now') : $t('app.chat.People.paid_free', 'Anyone can join again')); }).catch(e => show(e.message, true));
  return (<View style={{ marginVertical: S.sm }}>
    <Text style={[ct.h3, { marginBottom: S.xs }]}>{$t('app.chat.People.paid_title', 'Who can join')}</Text>
    <Text style={[ct.small, { marginBottom: S.sm }]}>{tiers.length ? $t('app.chat.People.paid_sub', 'Tie this Hood to one of your memberships. People who are already in stay.') : $t('app.chat.People.paid_none', 'Open a membership tier in Earn to make this Hood members-only.')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
      <CChip label={$t('app.chat.People.paid_anyone', 'Anyone')} active={!st.tier} onPress={() => pick(null)} />
      {tiers.map(x => <CChip key={x.id} label={`${x.name} · ${inr(x.price)}`} active={st.tier?.id === x.id} onPress={() => pick(x.id)} />)}
    </View>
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
      <View style={{ flex: 1 }}><Text style={[ct.h3, { fontSize: vfs(15) }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{r.user.name}</Text><Text style={ct.small} numberOfLines={2}>{r.note || r.user.handle}</Text></View>
      <CBtn small title={$t("app.chat.screens.People.approve", "Approve")} onPress={() => decide(r.user.id, 'approve')} /><CBtn small kind="ghost" title={$t("app.chat.screens.People.decline", "Decline")} onPress={() => decide(r.user.id, 'reject')} />
    </View>)}
  </CCard>);
}
/** Hood member list with moderation: mods+ can remove or ban anyone ranked below them; the owner sets roles. */
function HoodMembers({ tid, myRole, show, perms, reloadPerms }: { tid: string; myRole: string; show: (m: string, err?: boolean) => void; perms: HoodPerms | null; reloadPerms: () => void }) {
  const [open, setOpen] = useState(false); const [data, setData] = useState<{ total: number; items: any[]; nextOffset: number | null } | null>(null);
  const load = (offset = 0) => call<any>('GET', `/towns/${tid}/members?offset=${offset}`).then(r => setData(d => (offset && d ? { ...r, items: [...d.items, ...r.items] } : r))).catch(e => show(e.message, true));
  const [bans, setBans] = useState<any[]>([]); const loadBans = () => call<any[]>('GET', `/towns/${tid}/bans`).then(setBans).catch(() => setBans([]));
  useEffect(() => { if (open && !data) load(); if (open && (RANK[myRole] ?? 0) >= 1) loadBans(); }, [open]);
  const mine = RANK[myRole] ?? 0;
  const act = (path: string, body: any, ok: string) => call('POST', path, body).then(() => { show(ok); load(); loadBans(); chat.town(tid).catch(() => {}); }).catch(e => show(e.message, true));
  return (
    <CCard style={{ marginTop: 14 }}>
      <Pressable hitSlop={{ top: 10, bottom: 10, left: 12, right: 12 }} onPress={() => setOpen(!open)} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }} accessibilityRole="button">
        <ChatIcon name="friends" size={20} color={CC.teal} /><Text style={[ct.h3, { flex: 1 }]}>{$t("app.chat.screens.People.members_3", "Members")}{data ? ` · ${data.total}` : ''}</Text><ChatIcon name={open ? 'close' : 'plus'} size={16} color={CC.inkSoft} />
      </Pressable>
      {open && data ? data.items.map(m => { const can = !m.me && mine >= 1 && (RANK[m.role] ?? 0) < mine; return (
        <View key={m.user.id} style={{ paddingVertical: S.sm, borderTopWidth: 1, borderTopColor: CC.line, marginTop: S.sm }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
            <CAvatar name={m.user.name} h={m.user.hue ?? 190} size={34} />
            <View style={{ flex: 1 }}><Text style={[ct.h3, { fontSize: vfs(14) }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{m.user.name}{m.me ? ' (you)' : ''}</Text><Text style={ct.small}>{m.user.handle} · {m.role}</Text></View>
            {m.role === 'owner' ? <ChatIcon name="crown" size={16} color="#C98A00" /> : null}
            <RoleDot role={m.role} />
            <HoodBadges tid={tid} uid={m.user.id} />
          </View>
          <HoodPick tid={tid} uid={m.user.id} role={m.role} p={perms} reload={reloadPerms} show={show} />
          {can ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: S.sm }}>
            {myRole === 'owner' ? (['member', 'moderator', 'admin'] as const).filter(r => r !== m.role).map(r => <CChip key={r} label={`Make ${r}`} onPress={() => call('PATCH', `/towns/${tid}/members/${m.user.id}`, { role: r }).then(() => { show(`Now ${r}`); load(); }).catch(e => show(e.message, true))} />) : null}
            {myRole === 'owner' && m.role === 'admin' ? <CChip icon="crown" label={$t("app.chat.screens.People.make_owner", "Make owner")} onPress={() => asker.ask(`${m.user.name} will own this Hood. You stay as an admin, and only they can give it back.`, 'Hand over the local group', 'Hand over').then(yes => { if (yes) act(`/towns/${tid}/owner`, { uid: m.user.id }, `${m.user.name} now owns the Hood`); })} /> : null}
            <CChip icon="close" label={$t("app.chat.screens.People.remove", "Remove")} onPress={() => act(`/towns/${tid}/members/${m.user.id}/kick`, {}, 'Removed from the local group')} />
            <CChip icon="shield" label={$t("app.chat.screens.People.ban", "Ban")} onPress={() => act(`/towns/${tid}/members/${m.user.id}/ban`, { reason: 'Banned by moderators' }, 'Banned — they can’t rejoin')} />
          </View> : null}
        </View>); }) : null}
      {open && data?.nextOffset ? <CBtn small kind="ghost" title={$t("app.chat.screens.People.more_members", "More members")} style={{ marginTop: S.sm }} onPress={() => load(data.nextOffset!)} /> : null}
      {open && mine >= 1 && bans.length ? <View style={{ marginTop: S.md }}><Text style={[ct.tiny, { marginBottom: S.xs }]}>{$t("app.chat.screens.People.banned", "BANNED ·")} {bans.length}</Text>
        {bans.map(b => <View key={b.user.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: vsp(6) }}>
          <Text style={[ct.h3, { flex: 1, fontSize: vfs(14) }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{b.user.name} <Text style={ct.small}>{b.reason}</Text></Text>
          <CBtn small kind="ghost" title={$t("app.chat.screens.People.unban", "Unban")} onPress={() => call('DELETE', `/towns/${tid}/bans/${b.user.id}`).then(() => { show($t('app.chat.screens.People.unbanned_they_can_join_again', 'Unbanned — they can join again')); loadBans(); }).catch(e => show(e.message, true))} /></View>)}</View> : null}
    </CCard>
  );
}
const make_s = () => StyleSheet.create({
  mini: { width: 36, height: 36, borderRadius: 12, backgroundColor: CC.bg, alignItems: 'center', justifyContent: 'center' },
  card: { borderRadius: 30, padding: vsp(22), alignItems: 'center' }, qr: { marginTop: S.lg, padding: vsp(14), backgroundColor: '#fff', borderRadius: R.lg },
  tile: { height: 200, borderRadius: R.lg, padding: vsp(14), alignItems: 'center', justifyContent: 'center', overflow: 'hidden' },
  preview: { height: 240, borderRadius: 26, alignItems: 'center', justifyContent: 'center', padding: vsp(20) },
  moji: { padding: S.xs, borderRadius: 12, borderWidth: 2, borderColor: 'transparent', backgroundColor: CC.surface },
  townIcon: { width: 50, height: 50, borderRadius: R.md, alignItems: 'center', justifyContent: 'center' },
});
