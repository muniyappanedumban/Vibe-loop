import { vfs, vsp, TAP44 } from '../theme/tokens';
import { usePageWindow } from '../lib/pageWidth';
import { skyHero } from '../theme/skylineTheme';
import { searchRoute } from '../lib/searchPage';
import { linkInk } from '../lib/linkInk';
import { ProfileTabs } from '../components/ProfileTabs';
import { SkylineButtons } from '../components/SkylineButtons';
import { liveSheet } from '../theme/liveSheet';
import { useSkyline } from '../theme/skylineHooks';
import { design, partOf } from '../theme/designs';
import { Mo } from '../lib/motionKit';
import { sideRoom } from '../theme/designLook';
import { useGlowTabs, ProfileFace } from '../components/GlowProfileTabs';
import { ShareProfileCard } from '../components/ShareProfileCard';
import { t as $t } from '../lib/config';
import { nextStep } from '../lib/nextStep';
import { lensOf } from '../lib/config';
import { Lx } from '../lib/lexicon';
import React, { useEffect, useState } from 'react';
import { useFocusEffect } from '@react-navigation/native';
import { call } from '../lib/api';
import { isVideoUrl, posterOf } from '../lib/uploads';
import { View, Text, StyleSheet, Pressable, ScrollView } from 'react-native';
import { useSimple } from '../lib/simple';
import { Animated } from 'react-native';
import { useSwitch } from '../lib/config';
import { useAdsEntry } from '../ads/section';
import { LinearGradient } from 'expo-linear-gradient';
import Svg, { Rect } from 'react-native-svg';
import { C, PRISM, R, S, T, VIVID } from '../theme/tokens';
import { MeSectionCards } from './MeSections';
import { hueGround, inkOn } from '../lib/contrast';
import { Screen, Header, Card, Btn, Chip, Tag, DemoTag, ScoreRing, Thumb, Avatar, Section, Row, Field, Toggle, NotReady, useToast, IconBtn, Segmented, LoadState } from '../components/UI';
import { ProfileHero } from '../components/ProfileHero';
import { dropHeight, dropWidth } from '../lib/profileTheme';
import { GetStartedCard } from './GetStarted';
import { Icon, type IconName } from '../components/Icon'; import { ProfileNote } from '../components/ProfileNote';
import { useStore, balanceOf } from '../store/useStore';
import { loopScore } from '../lib/score';
import { useSocial, compact } from '../store/useSocial';
import { VibeMoji } from '../components/VibeMoji';
import { ago, money, DAY } from '../lib/util';
import { online } from '../lib/api';
import { switchModule, usePulse } from '../components/ModuleSwitch';
import { useMoney } from './Money2';
import { openLink } from '../lib/guard';
import { useConfig, useFeature, useStrings } from '../lib/config';
import { useViewer, useViewerOn } from '../components/MediaViewer';
import { gridSet, postOf, videoPost } from '../lib/viewerSet';
import { Media } from '../components/Lens';
import { mediaUri } from '../lib/mediaUri';
import { useChat } from '../chat/useChat';
import { Image, Linking } from 'react-native';
import { useSession as useSess } from '../lib/api';
import { publishOnline, payoutOnline } from '../lib/sync';

/** Hold-to-sign: the explicit human approval step that mints a one-time token. */
function SignButton({ title, onSigned, disabled }: { title: string; onSigned: () => void; disabled?: boolean }) {
  const skyOn = useSwitch('skyline');      // R190: no green under Skyline (money is the module's blue); OFF = today's green
  const [holding, setHolding] = useState(false);
  const off = skyOn && !!disabled, ink = off ? C.inkSoft : holding ? C.ink : '#fff';   // switched off: a quiet flat pill with readable words, as Btn
  return (
    <Pressable disabled={disabled} delayLongPress={900} onPressIn={() => setHolding(true)} onPressOut={() => setHolding(false)} onLongPress={() => { setHolding(false); onSigned(); }} accessibilityRole="button" accessibilityLabel={title} accessibilityState={{ disabled: !!disabled }} style={{ opacity: disabled && !skyOn ? 0.4 : 1 }}>
      <LinearGradient colors={off ? [C.violetSoft, C.violetSoft] : holding ? ([C.money, C.money]) : skyHero(PRISM as any)} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={s.sign}>
        <Icon name="fingerprint" color={ink} size={22} />
        <Text style={{ flexShrink: 1, color: ink, fontWeight: '700', fontSize: vfs(15) }}>{holding ? 'Keep holding…' : title}</Text>
      </LinearGradient>
    </Pressable>
  );
}

// EM-04 variants.profile: grid (3 across, default) · cover (2 across, bigger) · list (one per row)
const PROFILE_W = (() => { try { const v = require('../theme/applyTheme').TOKENS.social?.variants?.profile; return v === 'list' ? '100%' : v === 'cover' ? '49%' : '32%'; } catch { return '32%'; } })() as any;
export function Profile({ navigation }: any) {
  const simple = useSimple(); const words = simple ? { all: 'Posts', motion: 'Videos' } : { all: 'Posts', motion: 'Videos' };      // simple mode: photo, counts, Edit, Share, Tools, posts; the rest is on the Tools page
  const sky = useSkyline('glow');      // R190 Skyline choice 1: Edit and Share; null (switch OFF) = today's buttons
  const room = usePageWindow().width - (design() === 'tiles' ? 64 : 0) - sideRoom(partOf('bar')).left; const tight = room < 300;   // R110: Tiles keeps 64 px for its side bar; below 300 the buttons take two lines
  const narrowMe = room < 400;  // vlq #374: keep 'New post' on one line on small phones
  const hushNew = usePulse()['chat']; const chatOn = useConfig(x => x.cfg.modules.chat !== false && x.cfg.features.chatBubble !== false);   // the floating chat button stood over this page's cards
  const st = useStore(); const so = useSocial(); const moneyOn = useMoney(undefined, null), sells = useMoney(undefined, 'product'); const adsOn = useMoney('ads', 'ad_topup'); const prof = useChat(s => s.profile); const base = useSess(s => s.apiUrl); const screensCfg = useConfig(s => s.cfg.screens); const scr = (k: string) => screensCfg[k] !== false; const feats = useConfig(s => s.cfg.features);
  const menuCfg = useConfig(s => (s.cfg as any).menus?.profile) as any[] | undefined; const strings = useStrings(); const ads = useAdsEntry(); const adsSection = ads.show; const lrOn = useSwitch('learnRoute'), lrApp = useSwitch('learnRouteMobile'); const learnOn = lrOn && lrApp;
  // same switches the hard-coded rows use: money for Cash Flow, screen switches, follow requests and live camera features
  const gateRoute = (it: any) => !it.route ? true : it.route === 'CashFlow' ? moneyOn : it.route === 'FollowRequests' ? feats.followRequests !== false : it.route === 'LiveCamera' ? feats.liveCamera !== false : scr(it.route);
  const released = st.loops.filter(l => l.status === 'released').length; const personasOn = useFeature('personas'); const reelOn = useFeature('lifeReel');
  // Signed in: the Drops grid + counts come from the server (/users/me/posts), not the local feed cache.
  const myParts = { reposts: useSwitch('repostsTab'), together: useSwitch('taggedTab') };      // my own tabs before the server answers: the same ones, so the row doesn't change under the finger
  const [srv, setSrv] = useState<{ items: any[]; user: any } | null>(null);
  const [postsLoading, setPostsLoading] = useState(false); const [postsErr, setPostsErr] = useState<string | null>(null);
  const loadPosts = React.useCallback(() => { if (!online()) return; setPostsLoading(true); call<any>('GET', '/users/me/posts').then(r => { setSrv(r); setPostsErr(null); }).catch((e: any) => setPostsErr(e?.message || 'Could not load your posts')).finally(() => setPostsLoading(false)); }, []);
  useFocusEffect(React.useCallback(() => { loadPosts(); }, [so.posts.length, loadPosts]));
  const local = so.posts.filter(p => p.mine);
  const mine = srv ? srv.items : local;
  const [tab, setTab] = useState<'all' | 'motion' | 'photo' | 'saved' | 'liked'>('all'); /* the grid is drawn 12 at a time, as Home draws 8 (40 pictures in one go stuttered on a phone) */ const [shown, setShown] = useState(12); useEffect(() => setShown(12), [tab]); const gt = useGlowTabs(tab, setTab, true);   // this screen is always my own profile   // R171 (OFF)
  const shareCardOn = useConfig(c => (c.cfg.features as any).shareProfileCard === true); const [showShare, setShowShare] = useState(false); const [linkTap, setLinkTap] = useState(''); const [hlSwipes, setHlSwipes] = useState(0);   // R95 share-profile card (OFF)
  const grid = gt.items ? gt.items : tab === 'all' ? mine : mine.filter((p: any) => (tab === 'motion' ? p.kind === 'motion' || p.mediaKind === 'video' : p.kind === 'photo' || p.kind === 'carousel')); const dropCount = srv?.user?.posts ?? mine.length;
  const nv = useViewer(); const nvOn = useViewerOn(); const openDrop = (p: any) => { const set = nvOn || videoPost(p) ? gridSet(grid, p.id, x => mediaUri(x)!) : null; if (!set) return navigation.navigate('PostDetail', { id: p.id }); nv.open({ ...set, actions: it => { nv.close(); navigation.navigate('PostDetail', { id: postOf(it.key) }); } }); };
  const acct = useSess(x => x.accounts.find(a => a.id === x.activeId));
  const [hl, setHl] = useState<any[]>([]);  // real highlights (saved Blinks); the old hard-coded "Forever Sparks" row is gone
  const [hlErr, setHlErr] = useState<string | null>(null);
  const loadHl = React.useCallback(() => { if (online()) call<any[]>('GET', '/users/me/highlights').then(r => { setHl((r ?? []).filter(h => h.count > 0)); setHlErr(null); }).catch((e: any) => setHlErr(e?.message || 'Could not load pinned')); }, []);
  useFocusEffect(React.useCallback(() => { loadHl(); }, [loadHl]));  // refresh after saving a highlight elsewhere
  const tabsOn = useSwitch('profileTabs'); const lineOn = useSwitch('profileLine');      // our own layout and the 24-hour line (OFF)
  const coverOn = useSwitch('profileCoverParallax'); const coverY = React.useRef(new Animated.Value(0)).current;   // R72 slice 3 (OFF = as before)
  return (
    <Screen pad={false} bottom={170} onScrollY={coverOn ? (y => coverY.setValue(y)) : undefined}>
      <ProfileHero ours={tabsOn} line={lineOn ? srv?.user?.moodDrop?.text : undefined} parallax={coverOn ? coverY : undefined} tag={simple && !(prof as any)?.tagline ? undefined : sky ? ((prof as any)?.tagline || 'Creator') : ((prof as any)?.tagline || 'CREATOR').toUpperCase()} onStat={k => navigation.navigate('FollowList', { uid: useSess.getState().activeId, tab: k === 'following' ? 'following' : 'followers', name: 'You' })}
        user={{ name: prof?.name ?? acct?.name ?? st.user.name, handle: prof?.handle ?? acct?.handle ?? st.user.handle, hue: acct?.hue ?? 280, avatar: prof?.avatar_social ?? srv?.user?.avatar, cover: prof?.cover ?? srv?.user?.cover,
          profileVideo: prof?.profile_video ?? srv?.user?.profileVideo, movingFace: prof ? prof.moving_face : srv?.user?.movingFace, pronouns: prof?.pronouns, ...(srv || !online() ? { posts: dropCount, followers: srv?.user?.followers ?? 0, following: srv?.user?.following ?? so.following.length } : {}), theme: srv?.user?.theme, song: srv?.user?.song, thanksFrame: srv?.user?.thanksFrame, aiPerson: srv?.user?.aiPerson }}
        top={<><IconBtn dark name="search" label={$t("app.screens.Money.search", "Search")} onPress={() => navigation.navigate(searchRoute(useConfig.getState().cfg.features))} />{!simple && chatOn ? <IconBtn dark name="chat" label={$t('app.screens.Money.open_hush', 'Open Hush')} badge={hushNew} onPress={() => switchModule(navigation, 'chat')} /> : null}<IconBtn dark name="gear" label={$t("app.screens.Money.settings", "Settings")} onPress={() => navigation.navigate('SettingsHub')} /></>} />
      <View style={{ paddingHorizontal: vsp(20) }}>
        <Text style={[T.body, { marginTop: S.sm, lineHeight: 20 }]}>{prof?.social_bio || so.bio}</Text>
        {(prof?.links?.length || (sells && feats.store && !simple)) ? <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: S.sm, marginTop: 10 }}>
          {(prof?.links ?? []).map((l: string) => <Mo key={l} motionKey="glow.r72_profile_creator_bio_link_press" trigger={linkTap === l}><Chip icon="link" label={l.replace(/^https?:\/\//, '').slice(0, 28)} onPress={() => { setLinkTap(l); Linking.openURL(/^https?:/.test(l) ? l : 'https://' + l).catch(() => {}); }} /></Mo>)}
          {sells && feats.store && !simple ? <Chip icon="shop" label={$t("app.screens.Money.my_stash", "My Stash")} onPress={() => navigation.navigate('Stash')} /> : null}</View> : null}
        {shareCardOn && !sky ? <View style={{ flexDirection: 'row', marginTop: S.sm }}><Chip icon="link" label={$t("app.screens.Money.share_profile", "Share profile")} active={showShare} onPress={() => setShowShare(v => !v)} /></View> : null}
        {showShare ? <Mo motionKey="glow.r72_profile_creator_share_profile_card_flip" now>{shareCardOn && showShare ? <ShareProfileCard name={prof?.name ?? acct?.name ?? st.user.name} handle={prof?.handle ?? acct?.handle ?? st.user.handle} onForward={() => navigation.navigate('ShareToChat', { type: 'profile', id: prof?.handle ?? acct?.handle ?? st.user.handle, title: prof?.name ?? acct?.name ?? st.user.name })} /> : null}</Mo> : null}
        {/* vlq #374: one even row — same 42 px height for buttons and icon buttons; "New post" never wraps */}
        <ProfileNote uid={useSess.getState().activeId ?? ''} own />
        {gt.on ? <ProfileFace face={gt.face} setFace={gt.setFace} /> : null}
        {gt.publicFace ? null : <View style={[{ flexDirection: 'row', gap: S.sm, marginTop: 14, alignItems: 'center' }, (tight || sky) && { flexWrap: 'wrap' }]}>
          {sky ? <SkylineButtons sky={sky} primary={$t("app.screens.Money.edit", "Edit")} onPrimary={() => navigation.navigate('EditProfile')}
            secondary={$t("app.screens.Money.share", "Share")} onSecondary={() => (shareCardOn ? setShowShare(v => !v) : navigation.navigate('MyCode'))} />
            : <Btn small title={$t("app.screens.Money.edit_profile", "Edit profile")} kind="ink" style={{ flex: 1, minWidth: tight ? 92 : undefined }} onPress={() => navigation.navigate('EditProfile')} />}
          {simple ? <IconTile icon="layers" title={$t("app.screens.Money.tools", "Tools")} onPress={() => navigation.navigate('ProfileTools')} /> : <>{personasOn && online() ? <IconTile icon="users" title={$t("app.screens.Money.personas", "Personas")} onPress={() => navigation.navigate('Personas')} /> : null}
          {reelOn && online() ? <IconTile icon="spark" title={$t("app.screens.Money.lifereel", "Yearbook")} onPress={() => navigation.navigate('LifeReel')} /> : null}
          {adsOn && online() ? <IconTile icon="chart" title={$t("app.screens.Money.promote_my_profile", "Promote my profile")} onPress={() => navigation.navigate('BusinessCampaignNew', { kind: 'profile_promotion' })} /> : null}
          {learnOn && online() ? <IconTile icon="book" title={$t("app.screens.Money.learn_route", "Learn Route")} onPress={() => navigation.navigate('LearnRouteHome')} /> : null}
          {adsSection && online() ? <IconTile icon="shop" title={$t("app.screens.Money.ads_manager", "Ads Manager")} onPress={() => ads.open(navigation)} /> : null}
          <Btn small title={$t('app.screens.Money.new_post', 'New post')} icon="plus" style={{ flex: 1, minWidth: sky && !narrowMe ? 128 : 92 }} onPress={() => navigation.navigate('NewPost')} /></>}
        </View>}
        {simple ? null : <GetStartedCard navigation={navigation} />}
        {hl.length ? <Section title={$t("app.screens.Money.highlights", "Glints")} action="Manage" onAction={() => navigation.navigate('Highlights')}>
          <Mo motionKey="glow.r72_profile_creator_story_highlights_scroll_snap" trigger={hlSwipes}><ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 14 }} onScrollEndDrag={() => setHlSwipes(n => n + 1)}>{hl.map(h => (
            <Pressable key={h.id} style={{ alignItems: 'center', width: 72 }} onPress={() => navigation.navigate('Highlights')} accessibilityRole="button" accessibilityLabel={`Highlight ${h.title}`}>
              <LinearGradient colors={VIVID as any} style={{ width: 66, height: 66, borderRadius: 33, padding: vsp(3) }}><View style={{ flex: 1, borderRadius: 30, backgroundColor: hueGround(h.hue), alignItems: 'center', justifyContent: 'center', borderWidth: 2, borderColor: C.bg }}><Icon name="star" size={20} color="#fff" /></View></LinearGradient>
              <Text style={{ fontSize: vfs(11), fontWeight: '700', marginTop: S.xs, color: C.ink }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{h.title}</Text></Pressable>))}</ScrollView></Mo>
        </Section> : hlErr ? <LoadState err={hlErr} onRetry={loadHl} /> : online() && !simple ? <Pressable onPress={() => navigation.navigate('Highlights')} style={[TAP44, { marginTop: S.lg, alignItems: 'flex-start' }]} accessibilityRole="button"><Text style={{ color: linkInk(), fontWeight: '700' }}>+ <Lx s="Pin your stories" /></Text></Pressable> : null}
        {tabsOn ? <>{nv.viewer}<ProfileTabs own uid={useSess.getState().activeId ?? ''} name={prof?.name ?? ''} posts={mine} parts={srv?.user?.parts ?? myParts} navigation={navigation} open={p => { if (online()) openDrop(p); }} empty={$t("app.screens.Money.your_drops_show_up_here_tap_to_make_your", "Your Drops show up here. Tap + to make your first one.")}
          more={gt.options.length ? { options: gt.options, tab, setTab, items: gt.items, err: gt.err, older: gt.older, retry: gt.retry, loading: gt.loading } : undefined} state={postsErr ? <LoadState err={postsErr} onRetry={loadPosts} /> : !srv && postsLoading ? <LoadState loading /> : null} /></> : <>
        <Mo motionKey="glow.r72_profile_creator_tab_indicator_stretch" trigger={tab}><Segmented style={{ marginTop: S.lg }} options={[{ key: 'all', label: words.all }, { key: 'motion', label: words.motion }, { key: 'photo', label: 'Photos' }, ...gt.options]} value={tab} onChange={setTab} /></Mo>
        <Section title={gt.items ? `${gt.title} · ${grid.length}` : `${tab === 'motion' ? words.motion : tab === 'photo' ? 'Photos' : words.all} · ${tab === 'all' ? dropCount : grid.length}`}>
          {gt.err ? <LoadState err={gt.err} onRetry={gt.retry} /> : gt.loading ? <LoadState loading /> : null}
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{nv.viewer}{grid.slice(0, shown).map((p, gi) => (
            <Pressable key={p.id} style={{ width: dropWidth(srv?.user?.theme, gi, PROFILE_W) as any }} accessibilityRole="button" accessibilityLabel={`Open post ${p.text.slice(0, 20)}`} onPress={() => online() && openDrop(p)}>{p.kind === 'thought' ? <View style={[s.gridT, { backgroundColor: p.bg ?? C.violet }]}><Text style={{ color: inkOn(p.bg ?? C.violet), fontWeight: '700', fontSize: vfs(11) }} numberOfLines={5}>{p.text}</Text></View> : <View><Media uri={(p as any).mediaKind === 'video' || isVideoUrl(p.mediaUrl) ? posterOf(p) : mediaUri(p.mediaUrl)} hue={p.hue} lens={lensOf(p)} h={dropHeight(srv?.user?.theme, gi, 150)} radius={6} />{(p as any).mediaKind === 'video' || isVideoUrl(p.mediaUrl) ? <View style={s.play}><Icon name="play" size={12} color="#fff" /></View> : null}</View>}</Pressable>))}</View>
          {postsErr ? <LoadState err={postsErr} onRetry={loadPosts} /> : !srv && postsLoading ? <LoadState loading /> : gt.items ? (!gt.items.length && !gt.err && !gt.loading ? <Text style={T.small}>{$t('app.components.ProfileTabs.nothing', 'Nothing here yet.')}</Text> : null) : !mine.length ? <LoadState empty={$t("app.screens.Money.your_drops_show_up_here_tap_to_make_your", "Your Drops show up here. Tap + to make your first one.")} {...nextStep({ route: 'NewPost', params: { mode: 'post' }, title: $t('app.next.post', 'Make a post') })} /> : null}
          {grid.length > shown ? <Btn small kind="ghost" title={$t('app.next.more', 'Show more')} onPress={() => setShown(n => n + 12)} style={{ marginTop: 10 }} /> : gt.older ? <Btn small kind="ghost" title={$t('app.next.more', 'Show more')} onPress={gt.older} style={{ marginTop: 10 }} /> : null}
        </Section></>}
        {/* vlq #374: section cards (config menus.meSections) instead of one long list; Open Hush lives in the Glow⇄Hush switch */}
        {simple ? null : <MeSectionCards module="social" navigation={navigation} title={$t("app.screens.Money.tools", "Tools")} />}
      </View>
    </Screen>
  );
}

const s = liveSheet(() => StyleSheet.create({
  sign: { height: 60, borderRadius: R.pill, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 10 },
  prof: { borderRadius: 32, padding: vsp(18), overflow: 'hidden' },
  glow: { position: 'absolute', width: 260, height: 260, borderRadius: 130, backgroundColor: C.pink, opacity: 0.22, left: -80, bottom: -120 },
  cover: { height: 170, paddingTop: vsp(50), paddingHorizontal: vsp(20) },
  mood: { position: 'absolute', right: -6, bottom: -4, backgroundColor: C.bg, borderRadius: 20, padding: vsp(2) },
  hl: { width: 64, height: 64, borderRadius: 32, borderWidth: 2, borderColor: C.line, backgroundColor: C.surface, alignItems: 'center', justifyContent: 'center' },
  play: { position: 'absolute', top: 6, right: 6, backgroundColor: 'rgba(0,0,0,0.5)', borderRadius: R.sm, padding: S.xs },
  gridT: { height: 150, borderRadius: 14, padding: vsp(10), justifyContent: 'center' },
  go: { width: 52, height: 52, borderRadius: 18, backgroundColor: C.lime, alignItems: 'center', justifyContent: 'center' },
  bal: { borderRadius: 30, padding: vsp(20) },
}));

// owner 19 Dec: Me's buttons as small icon tiles with a short word under each (own icon set, tight sizes)
function IconTile({ icon, title, onPress }: { icon: IconName; title: string; onPress: () => void }) {
  return <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={title} style={{ width: 64, alignItems: 'center', gap: vsp(4) }}>
    <View style={{ width: 40, height: 40, borderRadius: 14, backgroundColor: C.violetSoft, alignItems: 'center', justifyContent: 'center' }}><Icon name={icon} size={20} color={C.violet} /></View>
    <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={{ fontSize: vfs(11), fontWeight: '700', color: C.inkSoft }}>{title}</Text></Pressable>;
}
