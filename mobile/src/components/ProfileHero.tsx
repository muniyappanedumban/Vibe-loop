// V7 profile header shared by your own profile and other people's: cover (profile video › cover photo › Glow gradient),
// avatar, name + handle, a StatStrip (Drops · Followers · Following) and, on other people, mutuals.
import { vfs, vsp } from '../theme/tokens';
import { hushShown } from '../lib/sides';
import { Seals } from './Seals';
import { liveSheet } from '../theme/liveSheet';
import { clipSource, showUrl } from '../lib/showUrl';
import { t as $t, useFeature } from '../lib/config';
import { count } from '../lib/plural';
import { MotionArt } from './MotionArt';
import { RipplePress, Shine, Settle, Drop, Mo } from '../lib/motionKit';
import React from 'react';
import { View, Text, Image, Platform, Pressable, StyleSheet, AppState, Animated } from 'react-native';
import { NavigationContext } from '@react-navigation/native';
import { LinearGradient } from 'expo-linear-gradient';
import { useVideoPlayer, VideoView } from 'expo-video';
import { ProfileSong, type Song } from './ProfileSong';
import { C, S, T, VIVID } from '../theme/tokens';
import { Avatar, StatStrip, Tag } from './UI';
import { lexText } from '../lib/lexicon';
import { design, partOf } from '../theme/designs';
import { isDark } from '../theme/appearance';
import { profileLook, avatarLook } from '../theme/designLook';
import { coverColours, nameFont, frameRadius, type ProfileTheme } from '../lib/profileTheme';
import { useSimple } from '../lib/simple';
import { isOwn, useOwn, useOwnWord } from '../lib/own';
import { useSkyline } from '../theme/skylineHooks';
import { Icon } from './Icon';
import { MovingFace } from './engines/MovingFace';
import { PrintOr } from '../engines/LoopPrint';

const abs = (u?: string | null) => showUrl(u);
const fmt = (n?: number) => (n === undefined ? '–' : n >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : n >= 1e4 ? `${Math.round(n / 1e3)}K` : n >= 1e3 ? `${(n / 1e3).toFixed(1)}K` : String(n));

function CoverVideo({ uri }: { uri: string }) {
  const player = useVideoPlayer(clipSource(uri), p => { p.loop = true; p.muted = true; p.play(); });
  const nav = React.useContext(NavigationContext);   // stops behind another screen or in the background
  React.useEffect(() => {
    const set = () => { try { if (AppState.currentState !== 'background' && (nav?.isFocused() ?? true)) player.play(); else player.pause(); } catch {} };
    const subs = [nav?.addListener('focus', set), nav?.addListener('blur', () => { try { player.pause(); } catch {} })]; const app = AppState.addEventListener('change', set);
    return () => { subs.forEach(f => f?.()); app.remove(); };
  }, [player, nav]);
  return <VideoView player={player} style={StyleSheet.absoluteFill} contentFit="cover" nativeControls={false} />;
}

export type HeroUser = { name: string; handle: string; hue?: number; avatar?: string | null; cover?: string | null; profileVideo?: string | null; /** the choices of their drawn photo, when it may move here (avatarMoods, OFF) */ movingFace?: unknown; pronouns?: string; badge?: boolean; /** the person says this profile shows an AI-made person */ aiPerson?: boolean; /** false: they keep their follower numbers to themselves */ numbers?: boolean;
  /** undefined: not read yet, shown as a dash */ posts?: number; followers?: number; following?: number; mutuals?: { count: number; sample: { id: string; name: string; hue?: number; avatar?: string | null }[] }; mutualFriends?: number; theme?: ProfileTheme | null; /** the thank-you ring for bringing friends (features.inviteRewards) */ thanksFrame?: boolean; song?: Song | null };

export function ProfileHero({ user, top, tag, onStat, onMutuals, onAvatar, parallax, ours, line }: { /** our own layout (features.profileTabs): the name and today's line on a wide cover */ ours?: boolean; line?: string | null; /** R72 slice 3 (features.profileCoverParallax): the page's scroll, the cover moves at half speed */ parallax?: Animated.Value; user: HeroUser; top?: React.ReactNode; tag?: string; onStat?: (k: 'posts' | 'followers' | 'following') => void; onMutuals?: () => void; onAvatar?: () => void }) {
  const lc = useFeature('lookCompact');      // 19 Dec: a low 3:1 cover (lookCompact OFF = today)
  const video = abs(user.profileVideo); const [badCover, setBadCover] = React.useState<string | null>(null); const cover = abs(user.cover) === badCover ? null : abs(user.cover);   // a cover that fails to load falls back to the colours
  const m = user.mutuals; const names = m?.sample.map(x => x.name.split(' ')[0]) ?? [];
  const mutualLine = m && m.count ? `Followed by ${names.slice(0, 2).join(', ')}${m.count > 2 ? ` and ${count(m.count - Math.min(2, names.length), $t("app.components.ProfileHero.other_one", "other"), $t("app.components.ProfileHero.other_other", "others"))}` : ''} you follow` : null;
  const base = profileLook(partOf('profile'), isDark()); const look = ours ? { ...(base ?? { cover: {}, statTiles: false, sheet: null, center: false }), nameOnCover: true } as NonNullable<typeof base> : base; const mid = look?.center ? { textAlign: 'center' as const } : null;   // R110: no design = today's header
  const paint = coverColours(user.theme), font = nameFont(user.theme, Platform.OS);   // P2: the owner's own look; none = as before
  const simple = useSimple(); const word = simple || isOwn() ? (x: string) => x : lexText;   // simple mode: Posts, Followers, Following
  const own = useOwn(), ownWord = useOwnWord();      // our own names for the numbers (ownNames, OFF)
  const stats = [{ label: simple || own ? 'Posts' : 'Drops', value: fmt(user.posts) }, { label: own ? ownWord('supporters', 'Followers') : 'Followers', value: fmt(user.followers) }, { label: own ? ownWord('picks', 'Following').replace(/^My (.)/, (_, c) => c.toUpperCase()) : 'Following', value: fmt(user.following) }].slice(0, user.numbers === false ? 1 : 3);
  const sky = useSkyline('glow'); const c = sky?.c;      // R190 Skyline choice 1 (cover with left avatar); null while the skyline switch is OFF: today's header
  const plain = <LinearGradient colors={(paint ?? c?.gradient ?? VIVID) as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={StyleSheet.absoluteFill} />, ground = paint ? plain : <PrintOr who={user.handle ?? ''}>{plain}</PrintOr>;      // loopPrint (OFF): the pattern of the @name; a look the person chose stays
  return (
    <View>
      <View style={[st.cover, lc ? { height: undefined, aspectRatio: 3 } : null, look?.cover, c && { ...(lc ? { aspectRatio: 3 } : { height: ours ? 232 : 120 }), borderBottomLeftRadius: 0, borderBottomRightRadius: 0, backgroundColor: c.accent }]} accessibilityLabel={video ? 'Profile video' : cover ? 'Cover photo' : undefined}>
        {parallax ? <Mo motionKey="glow.r72_profile_creator_header_parallax" style={StyleSheet.absoluteFill}><Animated.View style={[StyleSheet.absoluteFill, { transform: [{ translateY: parallax.interpolate({ inputRange: [-200, 0, 400], outputRange: [-100, 0, 200], extrapolate: 'clamp' }) }, { scale: parallax.interpolate({ inputRange: [-200, 0], outputRange: [1.4, 1], extrapolate: 'clamp' }) }] }]}>{video ? <CoverVideo uri={video} /> : cover ? <Settle motionKey="glow.cover_photo" style={StyleSheet.absoluteFill}><Image source={{ uri: cover }} style={StyleSheet.absoluteFill} resizeMode="cover" onError={() => setBadCover(cover)} /></Settle> : ground}</Animated.View></Mo> : null}
        {parallax ? null : video ? <CoverVideo uri={video} /> : cover ? <Settle motionKey="glow.cover_photo" style={StyleSheet.absoluteFill}><Image source={{ uri: cover }} style={StyleSheet.absoluteFill} resizeMode="cover" onError={() => setBadCover(cover)} /></Settle> : ground}
        <LinearGradient colors={['rgba(0,0,0,0.25)', 'rgba(0,0,0,0)']} style={[StyleSheet.absoluteFill, { height: 80 }]} pointerEvents="none" />
        {video ? <View style={st.vBadge}><Text style={st.vBadgeT}>{$t("app.components.ProfileHero.profile_video", "Profile video")}</Text></View> : null}
        <View style={st.topRow}>{top}</View>
        {look?.nameOnCover ? <><LinearGradient colors={['rgba(0,0,0,0)', 'rgba(0,0,0,0.72)']} style={st.veil} pointerEvents="none" />
          <View style={st.onCover} pointerEvents="none"><Text style={[T.h1, { color: '#fff' }, font]} numberOfLines={2} accessibilityRole="header">{user.name}</Text><Text style={[T.small, { color: 'rgba(255,255,255,0.88)' }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{user.handle}{user.pronouns ? ` · ${user.pronouns}` : ''}</Text>{line ? <Text style={{ color: '#fff', fontSize: vfs(14), fontWeight: '600', marginTop: 4 }} numberOfLines={2}>{line}</Text> : null}</View></> : null}
      </View>
      <View style={[{ paddingHorizontal: vsp(20), marginTop: -48 }, look?.sheet, c && { paddingHorizontal: vsp(18), marginTop: -40 }]}>
        <RipplePress motionKey="glow.avatar_tap" size={104} onPress={onAvatar} style={[st.avatarWrap, { borderRadius: frameRadius(user.theme, 104) ?? avatarLook(design(), 104)?.radius ?? 60 }, look?.center && { alignSelf: 'center', marginTop: 14 }, paint && { borderColor: paint[0] }, { alignItems: 'center', justifyContent: 'center' }, c && { borderRadius: (frameRadius(user.theme, 76) ?? 24) + 4, borderWidth: 4, borderColor: 'white', backgroundColor: 'white' }, user.thanksFrame === true && { borderColor: c?.accent ?? C.violet }]}><View accessibilityLabel={$t('app.components.ProfileHero.profile_photo', 'Profile photo')}>{c ? <Avatar name={user.name} hue={user.hue ?? 260} size={76} radius={frameRadius(user.theme, 76) ?? 24} uri={abs(user.avatar) ?? undefined} /> : <Avatar name={user.name} hue={user.hue ?? 260} size={96} ring uri={abs(user.avatar) ?? undefined} radius={frameRadius(user.theme, 96) ?? undefined} />}{user.movingFace ? <MovingFace you={user.movingFace} size={c ? 76 : 88} radius={frameRadius(user.theme, c ? 76 : 88) ?? (c ? 24 : 44)} /> : null}</View></RipplePress>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6, marginTop: 10, flexWrap: 'wrap', justifyContent: look?.center ? 'center' : 'flex-start' }}>
          {look?.nameOnCover ? null : <Text style={[T.h1, mid, sky && { fontFamily: sky.font.heading, fontSize: vfs(21), lineHeight: 31, fontWeight: '800', color: sky.c.ink }, { flexShrink: 1 }]} numberOfLines={2} accessibilityRole="header"><Text style={font}>{user.name}</Text></Text>}<Seals of={user} size={20} />{user.badge ? <Shine motionKey="glow.verified_badge"><View accessible accessibilityRole="image" accessibilityLabel={$t("app.components.ProfileHero.verified", "Verified")}><Icon name="check" size={18} color={C.violet} /></View></Shine> : null}{user.badge ? <MotionArt slot="admin.badge_artwork" motionKey="admin.badge_artwork" kind="fade" style={{ width: 22, height: 22 }} /> : null}{tag ? <Tag label={tag} /> : null}
        </View>
        {look?.nameOnCover ? null : <Text style={[T.small, mid, sky && { fontSize: vfs(13), color: sky.c.inkSoft }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.8}>{user.handle}{user.pronouns ? ` · ${user.pronouns}` : ''}</Text>}
        {user.aiPerson ? <View style={{ alignSelf: 'flex-start', marginTop: 8 }}><Tag label={$t('app.components.ProfileHero.ai_person', 'AI-made person')} /></View> : null}
        <ProfileSong song={user.song} />
        {mutualLine || user.mutualFriends ? (
          <Pressable onPress={onMutuals} disabled={!onMutuals} accessibilityRole={onMutuals ? 'button' : undefined} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 10 }}>
            {m?.sample.length ? <View style={{ flexDirection: 'row' }}>{m.sample.map((x, i) => <Mo key={x.id} motionKey="glow.r72_profile_creator_mutual_followers_stack" style={{ marginLeft: i ? -10 : 0, borderRadius: 14, borderWidth: 2, borderColor: C.bg }}><View><Avatar name={x.name} hue={x.hue ?? 260} size={24} uri={abs(x.avatar) ?? undefined} /></View></Mo>)}</View> : null}
            <Text style={[T.small, { flex: 1 }]} numberOfLines={2}>{[mutualLine, user.mutualFriends && hushShown() ? `${count(user.mutualFriends, $t("app.components.ProfileHero.mutual_friend_one", "mutual friend"), $t("app.components.ProfileHero.mutual_friend_other", "mutual friends"))} in Hush` : null].filter(Boolean).join(' · ')}</Text>
          </Pressable>) : null}
        <View style={{ marginTop: S.md }}>
          {(() => { const f = user.followers ?? 0; const m = [1000000, 100000, 10000, 1000].find(x => f >= x && f < x * 1.1); return m ? <Drop motionKey="glow.milestone" style={{ marginBottom: 8 }}><MotionArt slot="admin.milestone_art" motionKey="admin.milestone_art" kind="float" style={{ width: 48, height: 48 }} /><Text style={T.small}>{m >= 1000000 ? `${m / 1000000}M` : `${m / 1000}K`} {$t("app.components.ProfileHero.followers", "followers")}</Text></Drop> : null; })()}
          <Mo motionKey="glow.r72_profile_creator_follower_count_roll">{look?.statTiles ? <View style={{ flexDirection: 'row', gap: 8 }}>{stats.map(x => <View key={x.label} style={st.statTile} accessible accessibilityLabel={`${x.label}: ${x.value}`}><Text style={T.h2} numberOfLines={1} adjustsFontSizeToFit>{x.value}</Text><Text style={T.small} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{word(x.label)}</Text></View>)}</View>
            : sky ? <View style={[{ flexDirection: 'row', justifyContent: 'space-around', backgroundColor: sky.c.surface, borderRadius: 20, padding: vsp(12) }, sky.mode === 'light' ? sky.shadow.card : { borderWidth: 1, borderColor: sky.c.line }]}>{stats.map(x => <View key={x.label} style={{ alignItems: 'center' }} accessible accessibilityLabel={`${x.label}: ${x.value}`}><Text style={{ fontFamily: sky.font.heading, fontSize: vfs(17), fontWeight: '800', color: sky.c.ink }} numberOfLines={1}>{x.value}</Text><Text style={{ fontSize: vfs(11), color: sky.c.inkSoft }} numberOfLines={1}>{word(x.label)}</Text></View>)}</View>
            : <StatStrip motionKey="glow.stats" items={stats} />}</Mo>
          {onStat && user.numbers !== false ? <View style={[StyleSheet.absoluteFill, { flexDirection: 'row' }]}>
            <View style={{ flex: 1 }} />
            <Pressable style={{ flex: 1 }} onPress={() => onStat('followers')} accessibilityRole="button" accessibilityLabel={user.followers === undefined ? 'Followers' : `${user.followers} followers — see who`} />
            <Pressable style={{ flex: 1 }} onPress={() => onStat('following')} accessibilityRole="button" accessibilityLabel={user.following === undefined ? 'Following' : `Following ${user.following} — see who`} />
          </View> : null}
        </View>
      </View>
    </View>
  );
}

const st = liveSheet(() => StyleSheet.create({
  veil: { position: 'absolute', left: 0, right: 0, bottom: 0, height: 150 }, onCover: { position: 'absolute', left: 136, right: 16, bottom: 12 },   // beside the avatar, which overlaps the cover's lower left
  statTile: { flex: 1, backgroundColor: C.surface, borderRadius: 20, paddingVertical: vsp(14), paddingHorizontal: vsp(10), alignItems: 'center' },
  cover: { height: 190, borderBottomLeftRadius: 28, borderBottomRightRadius: 28, overflow: 'hidden', backgroundColor: C.night },
  topRow: { flexDirection: 'row', justifyContent: 'flex-end', gap: 8, paddingTop: vsp(48), paddingHorizontal: vsp(16) },
  vBadge: { position: 'absolute', left: 16, bottom: 14, backgroundColor: 'rgba(0,0,0,.45)', borderRadius: 12, paddingHorizontal: vsp(10), paddingVertical: vsp(4) },
  vBadgeT: { color: '#fff', fontWeight: '700', fontSize: vfs(12) },
  avatarWrap: { alignSelf: 'flex-start', borderRadius: 60, borderWidth: 4, borderColor: C.bg, backgroundColor: C.bg },
}));
