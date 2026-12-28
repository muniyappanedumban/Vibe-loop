import { tapBack } from '../lib/rtl';
import { usePageWindow, pageWidth } from '../lib/pageWidth';
import { TwoSides } from '../components/TwoSides';
import { sayWith } from '../lib/sayWith';
import { many } from '../lib/plural';
import { FirstLine } from '../components/Glyph';
import { linkInk } from '../lib/linkInk';
import { LOOP_VIDEO, useVideoLook, useVideoFont } from '../lib/videoLook';
import { arrange, useHomeLayout } from '../lib/homeArrange';
import { ActingAsChip } from '../components/ActingAsChip';
import { TripCards, TripStoryView } from './TripStory';
import { bootMark } from '../lib/bootMarks';
import { vfs, vsp, TAP44 } from '../theme/tokens';
import { TourSpot } from '../components/Tour';
import { payTitle, usePayShown } from '../lib/payShown';
import { SideTiles } from '../components/SideTiles';
import { useReduceMotion } from '../lib/motion';
import { storyRoom, storySecs } from '../lib/storyRoom';
import { AddYoursCard } from '../components/StoryMore';
import { StoryLine } from '../components/StoryLine';
import { HandSigns, useHandSigns, type HandAct } from '../engines/HandSigns';
import { HandsFreeChip, QuizSays, quizWord, useHandsFree } from './MoreParts';
import { LightStatusBar } from '../components/LightStatusBar';
import { hideBars } from '../lib/videoBars';
import { play, usePlayerCfg, usePlaying } from '../lib/playingNow';
import { videosFor } from '../lib/playing';
import { CatchMeUp, homeMosaic, Mosaic, OwnHello, StoryTiles } from '../components/OwnLook';
import { LiveSkyCard, useSkyIn } from '../engines/Sky';
import { useOwn, useOwnLook, useOwnWord } from '../lib/own';
import { WatchButtons } from '../components/WatchButtons';
import { newFromPicks } from '../lib/ownLook';
import { inkOn as readable } from '../lib/contrast';
import { useWatchSheet, WatchSound } from '../components/SoundControls';
import { KeptSpeaker } from '../components/SpeakerBtn';
import { useRajiMine } from '../lib/rajiMine';
import { useInboxUnread } from '../chat/useInboxUnread';
import { toBox, fromBox, mojiToText } from '../lib/mojiText'; import { dmWith, mayGoPlain } from '../chat/sealGate';
import { FlickSound, SwipeHint, useSwipeHint } from '../components/FlickParts';
import { liveSheet } from '../theme/liveSheet';
import { Lx } from '../lib/lexicon';
import { SkyGlyph } from '../components/SkyGlyph';
import { useSkyline } from '../theme/skylineHooks';
import { confirm } from '../lib/dialog';
import { pageAt } from '../lib/flickPage';
import { tall } from '../lib/tall';
import { layoutFor, avatarLook } from '../theme/designLook';
import { GlowMoods } from '../components/GlowMoods';
import { Seals } from '../components/Seals';
import { design, partOf } from '../theme/designs';
import { ELEVEN, headFont, isEleven, type HomePart } from '../theme/eleven';
import { ElevenFeed } from '../components/ElevenFeed';
import { isGone } from '../lib/gone';
import { catchUpIndex, catchUpOn, takeLastVisit, catchUpUserOff, hideCatchUp } from '../lib/catchUp';
import { t as $t } from '../lib/config';
import { WorthItLine } from '../components/WorthItLine';
import { CanvasDrawing } from '../components/CanvasDrawing';
import { Folded } from '../components/Folded';
import { sectionOn } from '../lib/creatorGrowth';
import { sectionOn as screenSectionOn } from '../lib/sectionSwitches';
import { canLike, canComment, controlsOn, COMMENTS_OFF } from '../lib/postInteractions';
import { TopicsBar } from '../components/TopicsBar';
import { autoMore, offerMore } from '../lib/topics';
import { isDoubleTap, doubleTapReacts, DOUBLE_TAP_MS } from '../lib/doubleTap';
import { pictureLabel } from '../lib/pictureLabel';
import { useBlinkShot } from '../lib/useBlinkShot';
import { MotionArt } from '../components/MotionArt';
import { FestivalDay } from '../components/FestivalDay';
import { lensOf } from '../lib/config';
import { askSetup } from '../lib/setupLeft';
import { PostDoors } from '../components/engines/live27/crowd';      // live engines, 26 Dec (each OFF)
import { tabAlias } from '../lib/tabs';
import { WhatNext } from '../components/WhatNext';
import { LoopsFirst, useHomeLook } from '../components/HomeLayoutCard';
import { AddEmailCard } from '../components/AddEmailCard';
import { refresh, useLiveSync } from '../lib/sync';
import { Wallpaper } from '../chat/Wallpaper';
import { useHomeWallpaper } from '../theme/homeWallpaper';
import { ClosedBlink } from '../components/LimitedBlink';
import { LivePoll, StoryTurn } from '../components/engines/StoryParts';
import { useEngineValues } from '../lib/socialEngines';
import { closedFor } from '../lib/blinkLimit';
import { SparkExtras } from '../chat/screens/Parity';
import { OfflinePill } from '../components/OfflinePill';
import { MissingParam, withParams } from '../components/RouteGuard';
import { BlinkStickers } from '../components/BlinkStickers';
import { FlickMore } from '../components/FlickMore';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { useShallow } from 'zustand/react/shallow';
import { useOutbox } from '../lib/outbox';
import { FlickEnd, FlickNone, FlickShape } from '../components/FlickPages';
import { AD_AFTER, asked, broke, came, cleared, endOf, left, pageOf, pagesOf, stillGood, tabOf, videoAt, WAIT_MS, without, type Tabs } from '../lib/flickTabs';
import { MojiInline } from '../components/MojiText';
import { foldsLong, FOLD_LINES } from '../lib/glowGaps';
import { useSwitch } from '../lib/config';
import { useSimple } from '../lib/simple';
import { MojiKeyButton, MojiKeyboard, useMojiField } from '../components/MojiKeyboard';
import { HOLDS } from '../lib/holds';
import { useVideoKeys } from '../lib/videoKeys';
import { HomePin } from '../components/HomePin';
import { usePullDown } from '../lib/pullDown';
import { Mo } from '../lib/motionKit';
import { MarkOr } from '../components/Mark';
import { Ev } from '../lib/motionEvent';
import { BoostedTag } from './Boost';
import { FadeInUp, SkeletonCard, Pulse, Fx, useMotion } from '../lib/motion';
import { usePlain } from '../lib/comfort';
import { Tagline } from '../components/Tagline';
import { Image, AccessibilityInfo, ActivityIndicator, Dimensions, Platform, View, Text, Pressable, ScrollView, StyleSheet, FlatList, useWindowDimensions, TextInput } from 'react-native';
import { FeedDial, MoodAvatar, CanvasAudio } from '../components/Signature';
import { AudioPost, SoundChip } from '../components/AudioPost';
import { untouched, useTravelOn } from '../lib/travel';
import { outside } from '../lib/playing'; import { OpenInPlayer } from '../components/OpenInPlayer';
import { Look360 } from '../components/Look360';
import { PlaceStrip } from './Travel';
import { QuestionCard, LinkCard, LinkBar } from '../components/PostKinds';
import { DishOnPost } from '../own/Dish';
import { ProductTags } from '../components/ProductTags';
import { OnPost } from '../ideas/Hooks';
import { viewStart, viewEnd, flushViews, seenBefore, useSeenSkip } from '../lib/views';
import { boostEnd, boostStart, dropBoosts, rememberBoosts } from '../lib/boostSeen';
import { LinearGradient } from 'expo-linear-gradient';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useBarSpace } from '../navigation/SkylineTabBar';
import { C, PRISM, R, S, T, VIVID, INK_ON_LIGHT, LOOK } from '../theme/tokens';
import { sendReport, reportWords, ReportState } from '../lib/report';
import { LoadState } from '../components/UI';
import { Screen, Header, Card, Btn, Chip, Tag, DemoTag, Thumb, Avatar, Section, Field, Row, IconBtn, useToast, hsl, StatStrip, shadow, NO_SHADOW, ctl } from '../components/UI';
import { Icon } from '../components/Icon';
import { VibeMoji } from '../components/VibeMoji';
import { quickPicks, reactionMoji, reactionName, REACTIONS, VIBEMOJI } from '../lib/vibemoji';
import { useSocial, creator, compact, Post, followLabel } from '../store/useSocial';
import { useStore } from '../store/useStore';
import { useBoostOn } from '../lib/boostOn';
import { ago } from '../lib/util';
import { useMoods } from '../lib/useMoods';
import { moodFor, moodLabel } from '../lib/moodList';
import { feature, useFeature, useT, useConfig } from '../lib/config';
import { useHiddenMoji, offered } from '../lib/mojiOffer';
import { useFocus } from '../lib/focusView';
import { ownEdit } from '../lib/trim';
import { Media } from '../components/Lens';
import { DENSE_GAP, railFit, railMost, TIGHT_GAP } from '../lib/railFit';
import { RailSpeaker, VideoClip, ClipPlace } from '../components/VideoClip';
import { isVideoUrl, posterOf } from '../lib/uploads';
import { oneCount, reactionsShown, reactionText } from '../lib/reactionCount';
import { ReactionSheet } from '../components/ReactionSheet';
import { adPages } from '../lib/adPages';
import { adStay, cameAfter, SponsoredCard, SponsoredPage, useAd, PreRollAd } from '../components/Sponsored';
import { PromoSlot } from '../components/PromoSlot';
import { SuggestBar, stickerToken, parseSticker } from '../components/SuggestBar';
import { shareOutside } from '../lib/shareOutside';
import { call as apiCall } from '../lib/api';
import { SaveMedia } from '../components/SaveMedia';
import { flash, useFlash, useRemoved } from '../lib/flash';
import { feedList, makePostActions } from '../lib/postActions';
import { QuickTapBar } from '../components/QuickTaps';
import { TOKENS } from '../theme/applyTheme';
// EM-04 #360 variant: Blink ring style chosen by the admin (gradient = today's look)
const RING = (TOKENS.social?.variants?.storyRing ?? 'gradient') as 'gradient' | 'solid' | 'dashed';
// EM-04 variants.reelOverlay: 'full' (default) shows every action; 'minimal' keeps react/comment/share/save and a 2-line caption.
const REEL_MIN = TOKENS.social?.variants?.reelOverlay === 'minimal';
import { isAudioUrl } from '../lib/uploads';
import { VoicePlayer } from '../chat/VoiceNote';
import { mediaUri } from '../lib/mediaUri';
import { silenceFeed } from '../components/VideoClip';
import { useMediaViewer } from '../chat/media';
import { useViewer, useViewerOn } from '../components/MediaViewer';
import { keyOf, postItems, videoPost } from '../lib/viewerSet';
import { WatchFeed } from '../components/WatchFeed';
import { nearScreen } from '../lib/nearScreen';
import { hide, watchList, type Hidden } from '../lib/watchFeed';
import { TopMenu, useTopCount } from '../components/MenuHost';
import { topFit, TopBtnCap } from '../lib/topFit';
import { DuetPlayer, DuetScore } from './Duet';
import { LoveBurst, NextLine, snapRate, type LoveRef } from '../components/engines/ClipFeed';
import { BrandDropsRail } from './BrandDrops';
import { Linking } from 'react-native';
import { chat, useChat } from '../chat/useChat'; import { hopChat } from '../chat/starRules'; import { vaultNow, useVaultForCounts } from '../chat/vault'; import { shownChat } from '../lib/vaultRules'; import { hushIsOpen } from '../components/HushLock';
import { online, useSession } from '../lib/api';
import { hushShown } from '../lib/sides';
import { switchModule, DSwitch, usePulse } from '../components/ModuleSwitch';
import { OutboxBanner } from './OutboxScreen';
import { EditedMedia } from '../components/EditedMedia';
import { CanvasText } from '../components/CanvasText';
import { Carousel, DualPhoto } from './PostMedia';
import { dualLayout, isDual } from '../lib/dual';
import { unreadNotices } from '../lib/counts';
import { OurApps, OurAppsTopButton } from '../components/OurApps';
import { MindfulPause } from '../components/MindfulPause';
import { keyboardLook } from '../theme/appearance';
import { noGreen, noGreenSoft, onSpark, skyTint } from '../theme/skylineTheme';
import { mediaUpdatedLabel } from '../lib/postVersions';     // R187 §19: Media updated (bg vibeloop4)
import { SearchEntry } from '../components/SearchEntry';
import { MyDayPin } from './MyDay';
import { circles } from '../lib/storyRow';
import { freshVideo } from '../lib/freshVideo';
import { RepostOf } from '../components/PostR72';
import { CreditLine, PostMarks, SwipeCare } from '../handy/live/Glow';
import { AnsweringTag } from '../components/SocialExtras';
import { PathChoices } from '../components/PostPaths';
import { DrawCard } from '../engines/Draw';
import { WordsUnder } from '../engines/PictureWords';
import { SignNote } from '../engines/EditedSigns';
import { MadeGameCard } from '../engines/Games';
import { DayArc } from '../engines/DayArc';
import { HangDoor } from '../chat/HangDoor';
import { FeelDial, FeelFace, FeelStrip, feelWays, isFeel } from '../engines/Feels';
import { flicksPath } from '../lib/chatExtras';
import { num } from '../lib/locale';

/** A grid tile is 47% of the page: ask for a picture that size (was 400 points, about 2x the tile, decoded on the first scroll). */
/** A post's place on our own VibeMap city view (owner: no Google map); hidden when travelMap is off. */
function OpenMapTag({ lat, lng, navigation }: { lat: number; lng: number; navigation: any }) {
  const on = useTravelOn('travelMap', 'glow'); if (!on) return null;
  return <Pressable onPress={() => navigation.navigate('CityMap', { side: 'glow', lat, lng })} accessibilityRole="button" style={TAP44}><Tag label={$t("app.screens.Social.open_map", "OPEN MAP")} /></Pressable>;
}
const tileSide = () => Math.round(pageWidth() * 0.47);
/** The day arc (dayArc, OFF) stands where the row stood; the row stays for days without stories and for more people than fit. */
export function SparkRow({ navigation }: any) { const arc = useSwitch('dayArc'), row = <StoryRow navigation={navigation} />; return <>{arc ? <DayArc navigation={navigation} row={row} /> : row}<HangDoor navigation={navigation} /></>; }
function StoryRow({ navigation }: any) {
  const sp = useSocial(s => s.sparks); const seen = useSocial(s => s.seenSparks); const me = useStore(s => s.user);
  const al = avatarLook(design(), 66); const sq = al ? { borderRadius: al.radius } : null;   // the ring follows the picture's shape
  const simple = useSimple();   // Simple LoopVib: "Your story"
  const own = useOwn();   // LoopVib places: tiles with words
  const sky = useSwitch('skyline');   // R190: under Skyline the top bar's search is the only one
  if (own) return <StoryTiles navigation={navigation} show={mediaUri} />;
  return (
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 14, paddingHorizontal: vsp(20), paddingTop: S.sm, paddingBottom: vsp(2) }} style={{ marginHorizontal: -20, marginTop: -S.sm }}>{/* room above the rings: the unseen ring grows a little and was cut at the top */}
      {sky ? null : <SearchEntry navigation={navigation} from="stories" />}
      <TourSpot id="blinks.short"><Pressable accessibilityRole="button" onPress={() => navigation.navigate('NewPost', { mode: 'story' })} style={{ alignItems: 'center', width: 66 }} accessibilityLabel={$t("app.screens.Social.create_a_blink", "Create a story")}>
        <View><Avatar name={me.name} hue={280} size={62} /><Ev motionKey="glow.add_blink" kind="pop" style={s.addSpark}><Icon name="plus" size={14} color={onSpark(C.ink)} stroke={3} /></Ev></View>
        <Text style={s.sparkName}>{simple ? $t("app.screens.Social.your_story", "Your story") : <Lx s={$t("app.screens.Social.your_blink", "Your Blink")} />}</Text>
      </Pressable></TourSpot>
      {circles(sp, seen).map(({ x, at: i, fresh: on }) => { const c = creator(x.by, (x as any).authors); return (
        <Pressable accessibilityRole="button" key={x.id} onPress={() => navigation.navigate('Sparks', { start: i })} style={{ alignItems: 'center', width: 66 }} accessibilityLabel={(x as any).suggested ? `${c.name}, ${$t('app.screens.Social.suggested_story', 'suggested story')}` : `${c.name}, story`}>
          <Pulse active={on}><Ev motionKey="glow.unseen_ring" kind="pop" when={on}><Ev motionKey="glow.seen_ring" kind="pop" when={!on} trigger={on}><LinearGradient colors={on ? (x.close ? [noGreenSoft(noGreen('#2BD9A8')), noGreen('#2FB67C')] : RING === 'solid' ? [C.violet, C.violet] : (VIVID as any)) : [C.line, C.line]} style={[s.sparkRing, sq, RING === 'dashed' && on ? { padding: 0, borderWidth: 3, borderStyle: 'dashed', borderColor: x.close ? noGreen('#2BD9A8') : C.violet, backgroundColor: 'transparent' } : null]}><View style={[s.sparkInner, sq && { borderRadius: sq.borderRadius - 3 }]}><Avatar name={c.name} hue={c.hue} size={54} /></View></LinearGradient></Ev></Ev><MotionArt slot="admin.festival_blink_ring" motionKey="admin.festival_blink_ring" kind="spin" style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0 }} /></Pulse>
          <Text style={s.sparkName} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{c.name.split(' ')[0]}</Text>
          {(x as any).suggested ? <Text style={{ textAlign: 'center', fontSize: vfs(11), color: C.inkSoft }}>{$t('app.screens.Social.suggested', 'Suggested')}</Text> : null}
        </Pressable>); })}
    </ScrollView>
  );
}

const WHY_ICON: Record<string, any> = { boost: 'bolt', relationship: 'users', interaction: 'chat', category: 'hash', engagement: 'heart', recency: 'clock', completion: 'play', popular: 'flame' };  // codes from GET /posts/{id}/why
/** A video that can't load: the server may have finished the edited one since (lib/freshVideo). */
const newVideo = (p: Post) => { if (online()) freshVideo<any>(p, id => apiCall<any>('GET', `/posts/${encodeURIComponent(id)}`), f => useSocial.setState({ posts: f(useSocial.getState().posts) })).catch(() => {}); };
const postActions = makePostActions<Post>({
  posts: () => useSocial.getState().posts, setPosts: f => useSocial.setState({ posts: f(useSocial.getState().posts) }),
  removed: () => useRemoved.getState().map, setRemoved: f => useRemoved.setState(x => ({ map: f(x.map) })),
  api: (m, path) => apiCall(m, path), flash, restored: () => useRemoved.setState(x => ({ tick: x.tick + 1 })),
});
export const PostCard = React.memo(PostCardRow);   // a row redraws only when its own props change
function PostCardRow(props: Parameters<typeof PostCardShown>[0]) { const gone = useSocial(s => isGone(s.blocked, props.p)); return gone ? null : (props.p as any).earlyAccess?.locked ? <EarlyLocked p={props.p} /> : <PostCardShown {...props} />; }
/** L1415 creator early access (earlyAccess, OFF): the server sends no words or files until this person has paid; the price is the admin's. */
function EarlyLocked({ p }: { p: Post }) {
  const e = (p as any).earlyAccess as { until: number; pricePaise: number | null }; const buys = usePayShown('early'); const { toast, show } = useToast();
  const hrs = Math.max(1, Math.ceil((e.until - Date.now()) / 3_600_000));
  const c = creator(p.by, p.authors);
  return <Card style={{ marginBottom: S.lg }}>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, marginBottom: S.sm }}>
      <MoodAvatar userId={p.by} name={c.name} hue={c.hue} size={40} /><View style={{ flex: 1 }}><Text style={{ fontWeight: '700', color: C.ink }} numberOfLines={1}>{c.name}</Text><Text style={T.small}>{ago(p.at)}</Text></View></View>
    <Text style={T.h3}>{$t('app.screens.Social.early_title', 'Early access')}</Text>
    <Text style={[T.small, { marginTop: S.xs }]}>{(buys ? $t('app.screens.Social.early_body', 'Fans who pay see this Drop now. Everyone sees it in about {h} h.') : $t('app.screens.Social.early_wait', 'Everyone sees this Drop in about {h} h.')).replace('{h}', String(hrs))}</Text>
    {e.pricePaise && buys ? <Btn small title={payTitle(`₹${e.pricePaise / 100}`)} style={{ marginTop: S.sm, alignSelf: 'flex-start' }}
      onPress={() => require('./Money2').checkout(`/posts/${encodeURIComponent(p.id)}/early-access/buy`, {}, show)} /> : null}{toast}</Card>;
}
function PostCardShown({ p, navigation, inDetail = false, active = true, onWatch, onHide }: { p: Post; navigation: any; inDetail?: boolean; active?: boolean; onWatch?: (p: Post, index: number) => void; onHide?: (p: Post, reason: string | null) => void }) {
  const lc = useFeature('lookCompact');      // 19 Dec compact action row (lookCompact OFF = today)
  const { hides } = useFocus(); const bare = hides('counts');   // Focus Viewing (OFF)
  const [preDone, setPreDone] = useState(false); const [ended, setEnded] = useState(false); const [postDone, setPostDone] = useState(false);   // vl9 21 Dec: the ad before a video, opened post only (video_pre, OFF)
  const plainCard = (useSimple() || lc) && !inDetail;   // owner 21 Dec: the compact look too   // simple mode: like, comment, share, save on the card; writing a comment is on its page
  const hushOn = useConfig(x => x.cfg.modules.chat !== false); const simpleShare = useSimple() && hushOn;   // Hush switched off: share goes out of the app
  const adOn = useConfig(x => screenSectionOn('BusinessCampaignNew', x.cfg.features as any));      // Ads Manager closed: no "Advertise" in the menu
  const plinkOn = useSwitch('privateShareLinks'); const codeOn = useSwitch('codePosts');
  const qrOn = useSwitch('postQr'); const copyOn = useSwitch('copyText');   // owner 12 Dec (d): share opens the post's QR + link page; long-press a caption to copy (both OFF)
  const moods = useMoods(); const moLike = useMotion('glow.like'); const moSave = useMotion('glow.save_post'); const moShare = useMotion('glow.share_sent');
  const moPoll = useMotion('glow.poll_vote'); const moHide = useMotion('glow.hide_post'); const moNi = useMotion('glow.not_interested'); const moMenu = useMotion('glow.post_menu'); const moUnlike = useMotion('glow.unlike'); const moTap = useMotion('glow.double_tap_photo');
  const [sharedTap, setSharedTap] = useState(0);   // glow.share_sent: only MY share slides the icon, not other people's live shares
  const tight = useWindowDimensions().width < 360; // 320–359dp phones: tighter action row so Save never spills off the card
  const placeRow = useTravelOn('travel', 'glow') && !!p.place;   // the place line, on the tags row (owner 29 Dec)
  // vl1 20 Dec (first-scroll jank): a row listens only to its own post's react, save and follow, not the whole store, so one like no longer redraws every row
  const myR = useSocial(x => x.myReacts[p.id]); const isSaved = useSocial(x => x.saved.includes(p.id)); const fl = useSocial(x => followLabel(x, p.by));
  const st = React.useMemo(() => ({ ...useSocial.getState(), myReacts: { [p.id]: myR } as Record<string, any>, saved: isSaved ? [p.id] : [], following: fl === 'Following' ? [p.by] : [], requested: fl === 'Requested' ? [p.by] : [] }), [p.id, p.by, myR, isSaved, fl]);
  const c = creator(p.by, p.authors); const mine = st.myReacts[p.id]; const feels = useSwitch('fiveFeels'); const [pick, setPick] = useState(false); const [cm, setCm] = useState(''); const mf = useMojiField(cm, setCm);
  const mv = useMediaViewer('glow'); const nv = useViewer(); const nvOn = useViewerOn(); const slide = React.useRef(0); const playHere = active && !mv.isOpen && !nv.isOpen;
  const openAuthor = () => { if (p.by !== 'me') return navigation.navigate('CreatorProfile', { id: p.by }); const names: string[] = navigation.getState?.()?.routeNames ?? []; const a = tabAlias('Profile'); navigation.navigate('Main', { screen: names.length && !names.includes(a) ? 'Profile' : a }); };   // vl2 20 Dec: a renamed tab missing from the simple bar made the tap dead
  const lastTap = React.useRef(0); const openT = React.useRef<ReturnType<typeof setTimeout> | null>(null); useEffect(() => () => { if (openT.current) clearTimeout(openT.current); }, []); const [burst, setBurst] = useState(false); const [lib, setLib] = useState(false); const [hop, setHop] = useState<string | null>(null);
  React.useEffect(() => { if (hop) { const t = setTimeout(() => setHop(null), 2000); return () => clearTimeout(t); } }, [hop]);
  // Inline feedback for Pin / poll vote (failures are surfaced, not swallowed); a pending vote blocks double taps.
  const [oops, setOops] = useState<string | null>(null); const [voting, setVoting] = useState<number | null>(null); const [pinBusy, setPinBusy] = useState(false);
  React.useEffect(() => { if (oops) { const t = setTimeout(() => setOops(null), 2500); return () => clearTimeout(t); } }, [oops]);
  const patchPost = (fn: (x: any) => any) => useSocial.setState(s => ({ posts: s.posts.map(x => (x.id === p.id ? fn(x) : x)) }));
  const togglePin = () => {
    if (pinBusy) return; const was = !!(p as any).pinned; setPinBusy(true); patchPost(x => ({ ...x, pinned: !was }));
    apiCall<any>('POST', `/posts/${p.id}/pin`).then(r => patchPost(x => ({ ...x, pinned: typeof r?.pinned === 'boolean' ? r.pinned : !was })))
      .catch(e => { patchPost(x => ({ ...x, pinned: was })); setOops(e?.message || 'Could not update pin — try again'); }).finally(() => setPinBusy(false));
  };
  const vote = (i: number) => {
    if (voting !== null) return; setVoting(i);
    apiCall<any>('POST', `/posts/${p.id}/vote`, { option: i }).then(r => patchPost(x => ({ ...x, poll: r.poll ?? r })))
      .catch(e => setOops(e?.message || 'Vote failed — try again')).finally(() => setVoting(null));
  };
  // vlq #377 (owner bug: own-post menu "not working"): every action shows its result; failures show the server message.
  const removed = useRemoved(x => x.map[p.id]);
  const askDelete = () => {
    const go = () => { postActions.remove(p); };
    confirm({ title: 'Delete this post?', message: feature('deletedPosts') ? $t('app.screens.MoreParts.delete_waits', 'It waits in Recently deleted first. You can put it back from there.') : 'It’s removed for good. This can’t be undone.', ok: 'Delete', destructive: true }).then(yes => { if (yes) go(); });
  };
  const openBoost = () => apiCall<any>('GET', '/boosts/quote?budget=10000').then(q => q?.enabled ? navigation.navigate('BoostCreate', { targetKind: 'post', targetId: p.id, title: p.text })
    : flash("Boost isn't available yet", 'err')).catch(e => flash(e?.message || "Boost isn't available yet", 'err'));
  const openAdvertise = () => apiCall<any>('GET', '/business/account').then(a => a?.status === 'verified' ? navigation.navigate('BusinessCampaignNew', { postId: p.id })
    : (flash(a ? 'Your business is still being verified — you can draft in Ads Manager' : 'Create a business account to advertise (we verify every advertiser)', 'err'), navigation.navigate('Business')))
    .catch(() => { flash('Create a business account to advertise (we verify every advertiser)', 'err'); navigation.navigate('Business'); });
  const p2c = useFeature('post2chat') && hushOn && online();
  const ctlOn = useConfig(x => controlsOn(x.cfg.features));
  const stageFeed = layoutFor(design()).feed === 'stage';
  const glassFeed = layoutFor(design()).feed === 'glass';   // R110 layouts: Aura = the photo floats inside the glass card, inset with rounded corners   // R110 layouts: Stage = one big photo with a veil (design off = today)
  const dlOn = useConfig(x => x.cfg.features.mediaDownloads === true) && !!(p.mediaUrl || p.media?.length);   // R90/§5: download with or without the label (server media_rights; OFF)
  const statsOn = useConfig(x => sectionOn({ features: x.cfg.features as any, defaults: (x.cfg as any).defaults }, 'glow', 'creatorAnalytics'));   // R62 (OFF)   // R44 #6: author's like/comment switches (OFF by default)
  const setTurnOff = (k: 'likesOff' | 'commentsOff', v: boolean) => apiCall<any>('PATCH', `/posts/${p.id}`, { [k]: v })
    .then(() => useSocial.setState(x => ({ posts: x.posts.map(q => q.id === p.id ? { ...q, [k]: v } : q) })))
    .catch((e: any) => setNo(e?.message ?? 'Not changed. Please try again.'));
  const following = st.following.includes(p.by);
  // "Not interested" + "Why am I seeing this?" (admin switch features.notInterested). Hiding is undoable.
  const niOn = useFeature('notInterested') && online() && p.by !== 'me';
  const [menu, setMenu] = useState(false); const boostOn = useBoostOn(menu); const hiddenMojis = useHiddenMoji(); const [sure, setSure] = useState(false); const [reported, setReported] = useState<ReportState>('idle'); const [no, setNo] = useState<string | null>(null); const [why, setWhy] = useState<{ reasons: string[]; details?: { code: string; text: string }[]; feedDial?: { text?: string } | null; boost?: { kind: string; text: string; note: string } | null } | null>(null); const [boostsOff, setBoostsOff] = useState(false); const [gone, setGone] = useState<{ reason: string; target: string } | null>(null);
  const [niAsk, setNiAsk] = useState(false);
  const WHY: [string, string][] = [['not_relevant', 'Not relevant'], ['repetitive', 'Seen too much'], ['seen', 'Already seen'], ['language', "Can't read it"], ['inappropriate', 'Not appropriate'], ['other', 'Other']];
  const mute = (days: '7d' | '30d') => apiCall<any>('POST', '/me/content-prefs', { module: 'glow', kind: 'mute', targetType: 'author', target: p.by, scope: 'posts', duration: days })
    .then(r => { setGone({ reason: 'muted', target: String(r.id) } as any); setMenu(false); }).catch((e: any) => { setMenu(false); flash(e?.message || $t("app.ux6.not_muted", "Not muted. Try again."), 'err'); });
  const notInterested = (reason: 'post' | 'author' | 'topic', why?: string) => apiCall<any>('POST', `/posts/${p.id}/not-interested`, { reason, ...(why ? { why } : {}) }).then(r => { setGone({ reason: r.reason ?? reason, target: r.target ?? (reason === 'post' ? p.id : p.by) }); setMenu(false); }).catch((e: any) => { setMenu(false); flash(e?.message || $t("app.ux6.not_done", "That didn't work. Try again."), 'err'); });
  const showWhy = () => apiCall<any>('GET', `/posts/${p.id}/why`).then(r => setWhy({ reasons: (r.reasons ?? []).map((x: any) => (typeof x === 'string' ? x : x.text ?? x.label ?? String(x))), details: r.details, feedDial: r.feedDial, boost: r.boost })).catch(() => setWhy({ reasons: ['Ranking details aren\'t available right now.'] }));
  const goneOnce = React.useRef(false); useEffect(() => { if (gone) { goneOnce.current = true; onHide?.(p, String(gone.reason)); } else if (goneOnce.current) { goneOnce.current = false; onHide?.(p, null); } }, [gone]);
  if (removed === 'deleted') return null;
  if (removed === 'archived') return (
    <Card style={{ marginBottom: S.lg, flexDirection: 'row', alignItems: 'center', gap: 10 }}>
      <Icon name="eye" size={18} color={C.inkSoft} />
      <Text style={[T.small, { flex: 1 }]}>{$t("app.screens.Social.archived_only_you_can_see_it_now_me_arch", "Archived — only you can see it now (Me → Archive).")}</Text>
      <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} onPress={() => { useFlash.setState({ cur: null }); postActions.undoArchive(p.id); }} accessibilityRole="button" accessibilityLabel={$t("app.screens.Social.undo_archive", "Undo archive")}><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.screens.Social.undo", "Undo")}</Text></Pressable>
    </Card>);
  if (gone) return (
    <Fx on={['archived', 'muted'].includes(gone.reason as string) ? moHide : moNi} kind="rise"><Card style={{ marginBottom: S.lg, flexDirection: 'row', alignItems: 'center', gap: 10 }}>
      <Icon name="eye" size={18} color={C.inkSoft} />
      <Text style={[T.small, { flex: 1 }]}>{(gone.reason as string) === 'muted' ? `${c.name} is muted for 7 days.` : gone.reason === 'author' ? `You'll see less from ${c.name}.` : 'Got it — you\'ll see fewer posts like this.'}</Text>
      <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} onPress={() => ((gone.reason as string) === 'muted' ? apiCall('DELETE', `/me/content-prefs/${gone.target}`) : apiCall('DELETE', `/me/not-interested/${gone.reason}/${encodeURIComponent(gone.target)}`)).then(() => setGone(null)).catch((e: any) => flash(e?.message || $t("app.ux6.undo_failed", "Couldn't undo. Try again."), 'err'))} accessibilityRole="button"><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.screens.Social.undo", "Undo")}</Text></Pressable>
    </Card></Fx>);
  const twoButtons = ['side', 'stack'].includes(dualLayout((p as any).canvas, p.media) ?? '') || (HOLDS.accessible === false && (p as any).mediaKind === 'video' && !!p.mediaUrl);   // each photo is its own button there; a video has its speaker in it, which VoiceOver could not reach
  const tapPicture = () => { const n = Date.now();
    if (isDoubleTap(n, lastTap.current)) { if (openT.current) clearTimeout(openT.current); openT.current = null; if (canLike(p)) { if (doubleTapReacts(st.myReacts[p.id])) st.react(p.id, 'heart'); setBurst(true); setTimeout(() => setBurst(false), 650); } lastTap.current = 0; return; }
    lastTap.current = n; openT.current = setTimeout(() => { openT.current = null; silenceFeed(); const full = { ...p, edit: ownEdit((p as any).edit) } as Post; if (onWatch && postItems(p, x => mediaUri(x)!).some(x => x.kind === 'video')) return onWatch(p, p.media && p.media.length > 1 ? slide.current : 0); if (!inDetail) return navigation.navigate('PostDetail', { id: p.id }); const n0 = p.media && p.media.length > 1 ? slide.current : 0; const m0 = p.media?.[n0]; const u = m0?.url ?? p.mediaUrl; if (u) nvOn ? nv.open({ items: postItems(full, x => mediaUri(x)!), currentKey: keyOf(p.id, n0), actions: () => { nv.close(); setMenu(true); } }) : mv.open({ uri: mediaUri(u)!, kind: (m0?.kind ?? ((p as any).mediaKind === 'video' ? 'video' : 'image')) as any, caption: p.text || undefined, edit: n0 === 0 ? (full as any).edit : null, photoEdit: (p as any).canvas?.photos?.[n0] ?? undefined }); }, 330); };
  return (
    <Card style={{ padding: 0, overflow: 'hidden', marginBottom: S.sm, ...(lc ? { marginBottom: LOOK.rowGap, borderRadius: LOOK.cardRadius, borderWidth: LOOK.border, borderColor: C.line, shadowOpacity: LOOK.shadowOpacity } : {}) }}>{/* 19 Dec compact look: white card, radius 18, thin border, 8 px gap (lookCompact OFF = today) */}
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: lc ? LOOK.rowGap : 10, paddingHorizontal: lc ? LOOK.cardPad : S.md, paddingVertical: S.sm }}>{/* owner 29 Dec: less empty space above the picture */}
        <Pressable onPress={openAuthor} accessibilityRole="button" accessibilityLabel={`Open ${c.name}'s profile`}><MoodAvatar userId={p.by === 'me' ? useSession.getState().activeId ?? undefined : p.by} name={c.name} hue={c.hue} size={36} /></Pressable>
        <View style={{ flex: 1 }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.xs }}><Text style={{ fontWeight: '700', color: C.ink, flexShrink: 1 }} onPress={openAuthor}>{c.name} {'badge' in c && c.badge ? <Icon name="shield" size={13} color={C.violet} /> : null}</Text><Seals of={c} /></View>
          <Text style={T.small} numberOfLines={2}>{(p as any).sponsored ? `${(p as any).sponsoredBy ? $t('app.hoodSponsor.by', 'Sponsored by {name}').replace('{name}', (p as any).sponsoredBy) : $t('app.campaign.sponsored', 'Sponsored')} · ` : ''}{p.audience === 'chosen' ? `${$t("app.screens.Studio.chosen", "Chosen people")} · ` : ''}{p.place ? `${p.place} · ` : ''}{ago(p.at)}{mediaUpdatedLabel((p as any).canvas) ? ` · ${$t("app.r187.media_updated", "Media updated")}` : ''}{p.mood ? ` · ${moodLabel(moods, p.mood)}` : ''}{p.aiMade ? ` · ${$t("app.screens.Social.ai_made", "Made with AI")}` : ''}</Text>
          {(p as any).boosted ? <View style={{ alignSelf: 'flex-start', marginTop: 2 }}><BoostedTag label={(p as any).boostLabel} /></View> : null}
          <PostMarks p={p} /><CreditLine p={p as any} />
        </View>
        {p.by !== 'me' ? <Chip label={followLabel(st, p.by)} active={followLabel(st, p.by) === 'Follow'} onPress={() => st.follow(p.by)} /> : <Pressable onPress={togglePin} disabled={pinBusy} accessibilityRole="button" accessibilityState={{ busy: pinBusy, selected: !!(p as any).pinned }} accessibilityLabel={$t("app.screens.Social.pin_to_profile_pin_3", "Pin to profile (Pin 3)")} style={TAP44}><Tag label={(p as any).pinned ? 'PINNED' : 'PIN'} /></Pressable>}
        <Pressable onPress={() => { setMenu(!menu); setWhy(null); setSure(false); }} hitSlop={10} accessibilityRole="button" accessibilityLabel={$t("app.screens.Social.post_options", "Post options")} style={TAP44}><Fx on={moMenu} kind="pop" changesOnly trigger={menu}><MarkOr id="VL_SOCIAL_MORE" size={20}><Icon name="more" size={20} color={C.inkSoft} /></MarkOr></Fx></Pressable>
      </View>
      {menu ? <View style={s.niMenu}>
        {p.by === 'me' ? (<>
          <Pressable onPress={() => { setMenu(false); navigation.navigate('EditPost', { id: p.id }); }} style={s.niRow} accessibilityRole="button"><Icon name="wand" size={16} color={C.ink} /><Text style={s.niT}>{$t("app.screens.Social.edit_post_caption_photos_videos", "Edit post · caption, photos, videos")}</Text></Pressable>
          {boostOn && (p as any).audience !== 'quiet' && (p as any).audience !== 'circle' && (p as any).audience !== 'chosen' ? <Pressable onPress={() => { setMenu(false); openBoost(); }} style={s.niRow} accessibilityRole="button"><Icon name="bolt" size={16} color={C.ink} /><Text style={s.niT}>{$t("app.screens.Social.boost_this_reach_more_people", "Boost this · reach more people")}</Text></Pressable> : null}
          {adOn && (p as any).audience !== 'quiet' && (p as any).audience !== 'circle' && (p as any).audience !== 'chosen' ? <Pressable onPress={() => { setMenu(false); openAdvertise(); }} style={s.niRow} accessibilityRole="button"><Icon name="chart" size={16} color={C.ink} /><Text style={s.niT}>{$t("app.screens.Social.advertise_this_drop_adforge_campaign", "Advertise this Drop · Adforge campaign")}</Text></Pressable> : null}
          {dlOn ? <SaveMedia postId={p.id} done={() => setMenu(false)} /> : null}
          {codeOn && !p.collab ? <Pressable onPress={() => { setMenu(false); navigation.navigate('LockPost', { id: p.id }); }} style={s.niRow} accessibilityRole="button"><Icon name="lock" size={16} color={C.ink} /><Text style={s.niT}>{$t('app.screens.SocialMore.lock', "Secret code")}</Text></Pressable> : null}
          {require('../lib/config').useConfig.getState().cfg?.features?.loopPaths === true ? <Pressable onPress={() => { setMenu(false); navigation.navigate('PostChoices', { id: p.id }); }} style={s.niRow} accessibilityRole="button"><Icon name="layers" size={16} color={C.ink} /><Text style={s.niT}>{$t('app.paths.title', 'What happens next')}</Text></Pressable> : null}
          {require('../lib/config').useConfig.getState().cfg?.features?.pictureWords === true && (p.mediaUrl || p.media?.length) && (p as any).mediaKind !== 'video' ? <Pressable onPress={() => { setMenu(false); navigation.navigate('PictureWords', { id: p.id }); }} style={s.niRow} accessibilityRole="button"><Icon name="text" size={16} color={C.ink} /><Text style={s.niT}>{$t('app.engines.PictureWords.title', 'Pictures in words')}</Text></Pressable> : null}
          {require('../lib/config').useConfig.getState().cfg?.features?.fairDraw === true ? <Pressable onPress={() => { setMenu(false); navigation.navigate('FairDraw', { id: p.id }); }} style={s.niRow} accessibilityRole="button"><Icon name="gift" size={16} color={C.ink} /><Text style={s.niT}>{$t('app.engines.Draw.new', 'Give something away')}</Text></Pressable> : null}
          {require('../lib/config').useConfig.getState().cfg?.features?.commentLink === true ? <Pressable onPress={() => { setMenu(false); navigation.navigate('CommentLinks', { postId: p.id }); }} style={s.niRow} accessibilityRole="button"><Icon name="comment" size={16} color={C.ink} /><Text style={s.niT}>{$t('app.screens.CommentLinks.menu', 'Send a link to who comments a word')}</Text></Pressable> : null}
          {plinkOn && (p as any).audience !== 'chosen' ? <Pressable onPress={() => { setMenu(false); navigation.navigate('PrivateLink', { id: p.id }); }} style={s.niRow} accessibilityRole="button"><Icon name="link" size={16} color={C.ink} /><Text style={s.niT}>{$t('app.screens.Social.private_link', 'Private link · ends by itself')}</Text></Pressable> : null}
          {statsOn ? <Pressable onPress={() => { setMenu(false); navigation.navigate('ReachWindows', { postId: p.id, mode: 'glow' }); }} style={s.niRow} accessibilityRole="button"><Icon name="chart" size={16} color={C.ink} /><Text style={s.niT}>{$t("app.screens.Social.analytics_reach_over_time", "Analytics · reach over time")}</Text></Pressable> : null}
          {(p as any).earlyAccess?.mine && (p as any).earlyAccess.priced ? <Pressable onPress={() => { setMenu(false); const ea = (p as any).earlyAccess; apiCall<any>('PUT', `/posts/${p.id}/early-access`, { hours: ea.until ? 0 : Math.min(24, ea.maxHours) }).then(() => { flash(ea.until ? $t('app.screens.Social.early_off', 'Everyone can see it now') : $t('app.screens.Social.early_on', 'Paying fans see it first')); }).catch((e: any) => flash(e.message, 'err')); }} style={s.niRow} accessibilityRole="button"><Icon name="star" size={16} color={C.ink} /><Text style={s.niT}>{(p as any).earlyAccess.until ? $t('app.screens.Social.early_end', 'End early access now') : $t('app.screens.Social.early_start', 'Early access for paying fans')}</Text></Pressable> : null}
          {ctlOn ? <Pressable onPress={() => setTurnOff('likesOff', canLike(p))} style={s.niRow} accessibilityRole="switch" accessibilityState={{ checked: !canLike(p) }}><Icon name="heart" size={16} color={C.ink} /><Text style={s.niT}>{canLike(p) ? 'Turn off likes' : 'Turn likes back on'}</Text></Pressable> : null}
          {ctlOn ? <Pressable onPress={() => setTurnOff('commentsOff', canComment(p))} style={s.niRow} accessibilityRole="switch" accessibilityState={{ checked: !canComment(p) }}><Icon name="comment" size={16} color={C.ink} /><Text style={s.niT}>{canComment(p) ? 'Turn off comments' : 'Turn comments back on'}</Text></Pressable> : null}
          {(p as any).mediaKind === 'video' && !(p as any).edit?.duetOf && require('../lib/config').useConfig.getState().cfg?.features?.greenScreen === true ? <Pressable onPress={() => { setMenu(false); navigation.navigate('GreenScreen', { id: p.id }); }} style={s.niRow} accessibilityRole="button"><Icon name="image" size={16} color={C.ink} /><Text style={s.niT}>{$t("app.screens.Social.green_screen", "Green screen")}</Text></Pressable> : null}
          {(p as any).mediaKind === 'video' && !(p as any).edit?.duetOf && (require('../lib/config').useConfig.getState().cfg?.features?.slowMagic === true || require('../lib/config').useConfig.getState().cfg?.features?.loopMagic === true) ? <Pressable onPress={() => { setMenu(false); navigation.navigate('SlowMagic', { id: p.id }); }} style={s.niRow} accessibilityRole="button"><Icon name="film" size={16} color={C.ink} /><Text style={s.niT}>{$t("app.screens.Social.slow_magic", "Slow Magic")}</Text></Pressable> : null}
          {require('../lib/config').useConfig.getState().cfg?.features?.vibeForge === true ? <Pressable onPress={() => { setMenu(false); navigation.navigate('ForgeTeam', { id: p.id }); }} style={s.niRow} accessibilityRole="button"><Icon name="users" size={16} color={C.ink} /><Text style={s.niT}>{$t("app.screens.Social.create_together", "Create together")}</Text></Pressable> : null}
          {require('../lib/config').useConfig.getState().cfg?.features?.creatorTools === true ? <Pressable onPress={() => { setMenu(false); navigation.navigate('DropTools', { id: p.id }); }} style={s.niRow} accessibilityRole="button"><Icon name="film" size={16} color={C.ink} /><Text style={s.niT}>{$t("app.screens.Social.drop_tools", "Drop tools")}</Text></Pressable> : null}
          <Pressable onPress={() => { setNo(null); apiCall('POST', `/posts/${p.id}/archive`).then(() => { setMenu(false); setGone({ reason: 'archived', target: p.id } as any); }).catch((e: any) => setNo(`Not archived. ${e?.message ?? 'Please try again.'}`)); }} style={s.niRow} accessibilityRole="button"><Icon name="eye" size={16} color={C.ink} /><Text style={s.niT}>{$t("app.screens.Social.archive_only_you_can_see_it", "Archive · only you can see it")}</Text></Pressable>
          <Pressable onPress={() => { setMenu(false); askDelete(); }} style={s.niRow} accessibilityRole="button" accessibilityLabel={$t("app.screens.Social.delete_post", "Delete post")}>
            <Icon name="trash" size={16} color={C.danger} /><Text style={[s.niT, { color: C.danger }]}>{$t("app.screens.Social.delete_post", "Delete post")}</Text></Pressable>
        </>) : (<>
          {(p as any).mediaKind === 'video' && !(p as any).edit?.duetOf && require('../lib/config').feature('duets') ? <Pressable onPress={() => { setMenu(false); navigation.navigate('Duet', { id: p.id }); }} style={s.niRow} accessibilityRole="button"><Icon name="play" size={16} color={C.ink} /><Text style={s.niT}>{$t("app.screens.Social.duet_with_this_video", "Pairclip with this video")}</Text></Pressable> : null}
          {require('../lib/config').useConfig.getState().cfg?.features?.loopBattles === true ? <Pressable onPress={() => { setMenu(false); navigation.navigate('LoopBattles', { theirPostId: p.id }); }} style={s.niRow} accessibilityRole="button"><Icon name="bolt" size={16} color={C.ink} /><Text style={s.niT}>{$t("app.screens.Social.loop_battle", "Ask for a Loop Battle")}</Text></Pressable> : null}
          {dlOn ? <SaveMedia postId={p.id} done={() => setMenu(false)} /> : null}
          {niOn ? <Pressable onPress={() => setNiAsk(!niAsk)} style={s.niRow} accessibilityRole="button"><Icon name="close" size={16} color={C.ink} /><Text style={s.niT}>{$t("app.screens.Social.not_interested_in_this_post", "Not interested in this post")}</Text></Pressable> : null}
          {niOn && niAsk ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, paddingHorizontal: S.md, paddingBottom: S.sm }}>{WHY.map(([k, l]) => <Chip key={k} label={l} onPress={() => notInterested('post', k)} />)}<Chip label={$t("app.screens.Social.skip", "Skip")} onPress={() => notInterested('post')} /></View> : null}
          {niOn && (p as any).interest ? <Pressable onPress={() => notInterested('topic', 'topic')} style={s.niRow} accessibilityRole="button"><Icon name="hash" size={16} color={C.ink} /><Text style={s.niT}>{sayWith($t('app.screens.Social.fewer_posts_about', "Fewer posts about {x}"), (p as any).interest)}</Text></Pressable> : null}
          {niOn ? <Pressable onPress={() => mute('7d')} style={s.niRow} accessibilityRole="button"><Icon name="bell" size={16} color={C.ink} /><Text style={s.niT} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{$t("app.screens.Social.mute", "Mute")} {c.name} {$t("app.screens.Social.for_7_days", "for 7 days")}</Text></Pressable> : null}
          {niOn ? <Pressable onPress={() => notInterested('author')} style={s.niRow} accessibilityRole="button"><Icon name="user" size={16} color={C.ink} /><Text style={s.niT} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{sayWith($t('app.screens.Social.show_less_from', "Show less from {x}"), c.name)}</Text></Pressable> : null}
          {niOn ? <Pressable onPress={showWhy} style={s.niRow} accessibilityRole="button"><Icon name="bulb" size={16} color={C.ink} /><Text style={s.niT}>{$t("app.screens.Social.why_am_i_seeing_this", "Why am I seeing this?")}</Text></Pressable> : null}
          {require('../lib/config').useConfig.getState().cfg?.features?.creatorTools === true ? <Pressable onPress={() => { setMenu(false); navigation.navigate('AskRemoval', { id: p.id }); }} style={s.niRow} accessibilityRole="button"><Icon name="user" size={16} color={C.ink} /><Text style={s.niT}>{$t("app.screens.Social.ask_them_to_take_it_down", "Ask them to take it down")}</Text></Pressable> : null}
          <Pressable onPress={() => { setNo(null); if (!online()) return setNo('Sign in to send a report.'); sendReport(apiCall, p.id, 'Reported from the feed', setReported, setNo); }} disabled={reported !== 'idle'} style={s.niRow} accessibilityRole="button"><Icon name="flag" size={16} color={C.ink} /><Text style={s.niT}>{reportWords(reported, 'Report post', 'Reported — our team will review it')}</Text></Pressable>
        </>)}
        {no ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, padding: S.md }]}>{no}</Text> : null}
        {why ? <View style={{ paddingHorizontal: S.md, paddingBottom: vsp(10) }}>
          <Text style={[T.tiny, { marginTop: S.xs }]}>{$t("app.screens.Social.why_you_re_seeing_this", "WHY YOU'RE SEEING THIS")}</Text>
          {(why.details?.length ? why.details : why.reasons.map(t => ({ code: 'reason', text: t }))).map((d, i) => (
            <View key={i} style={{ flexDirection: 'row', gap: S.sm, alignItems: 'flex-start', marginTop: 6 }}>
              <FirstLine of={T.small.fontSize}><Icon name={WHY_ICON[d.code] ?? 'bulb'} size={14} color={d.code === 'boost' ? C.lime : C.violet} /></FirstLine><Text style={[T.small, { flex: 1 }]}>{d.text}</Text></View>))}
          {!why.reasons.length && !why.details?.length ? <Text style={T.small}>{$t("app.screens.Social.it_s_a_fresh_post_from_your_network", "It's a fresh post from your network.")}</Text> : null}
          {why.feedDial?.text ? <Text style={[T.small, { marginTop: S.sm }]}>{why.feedDial.text}</Text> : null}
          {why.boost ? <View style={{ marginTop: S.sm, backgroundColor: skyTint('#FDE7F1'), borderRadius: R.sm, padding: S.sm }}><Text style={[T.small, { color: C.ink }]}>{why.boost.note}</Text>
            <Pressable hitSlop={{ top: 13, bottom: 13, left: 12, right: 12 }} onPress={() => apiCall<any>('GET', '/me/feed-dial').then(d => apiCall('PUT', '/me/feed-dial', { friends: d.friends, hype: d.hype, boosts: false })).then(() => setBoostsOff(true)).catch((e: any) => setNo(`Boosted posts are still on. ${e?.message ?? 'Please try again.'}`))} disabled={boostsOff} accessibilityRole="button" style={{ marginTop: 6 }}>
              <Text style={{ color: linkInk(), fontWeight: '700' }}>{boostsOff ? <>{$t("app.screens.Social.boosted_posts_turned_off", "Boosted posts turned off")} <SkyGlyph name="check" off="✓" size={14} tone="accent" /></> : 'Turn off boosted posts'}</Text></Pressable></View> : null}
          <Pressable hitSlop={{ top: 10, bottom: 10, left: 12, right: 12 }} onPress={() => { setMenu(false); navigation.navigate('Main', { screen: tabAlias('Home') }); }} accessibilityRole="button"><Text style={[T.small, { marginTop: S.sm, color: linkInk(), fontWeight: '700' }]}>{$t("app.screens.Social.tune_your_streamdial_on_home", "Tune your Streamdial on Home →")}</Text></Pressable></View> : null}
      </View> : null}
      <AnsweringTag post={p} /><PathChoices post={p} /><DrawCard post={p} /><MadeGameCard post={p} />
      {inDetail && p.kind !== 'thought' && (p.mediaUrl || p.media?.length) && (p.text ?? '').trim() ? <Text numberOfLines={2} accessibilityRole="header" style={{ fontSize: vfs(22), lineHeight: vfs(28), fontWeight: '800', color: C.ink, marginHorizontal: S.md, marginBottom: S.sm }}>{(p.text ?? '').trim().split('\n')[0]}</Text> : null}{/* round D: the open post has a big title (first caption line) */}
      {(p.kind as string) === 'question' ? <QuestionCard p={p} onAnswer={() => navigation.navigate('PostDetail', { id: p.id })} /> : (p.kind as string) === 'link' ? <LinkCard p={p} /> : (p as any).canvas?.repostOf ? <RepostOf p={p} navigation={navigation} /> : p.kind === 'thought' ? (
        <View style={[s.thought, { backgroundColor: p.bg ?? C.violet }, thoughtAr((p as any).canvas?.aspect)]}><ThoughtText text={p.text ?? ''} style={[s.thoughtT, { color: readable(p.bg ?? C.violet) }]} /></View>
      ) : p.kind === 'audio' && p.mediaUrl ? <AudioPost url={p.mediaUrl} text={p.text} durationSec={(p as any).durationSec} /> : (
        <Pressable accessibilityRole="button" onPress={tapPicture} accessible={!twoButtons} onLongPress={() => p.kind === 'motion' && !simpleShare && navigation.navigate('Main', { screen: tabAlias('Motion') })} accessibilityLabel={pictureLabel(p as any, c.name)} accessibilityHint={inDetail ? "Double tap to like" : "Tap to open, double tap to like"}>
          {p.media && p.media.length > 1 ? <View>{isDual((p as any).layout ? { ...(p as any).canvas, __layout: (p as any).layout } : (p as any).canvas, p.media) ? <DualPhoto onTap={tapPicture} labels={require('../lib/config').useConfig.getState().cfg?.features?.nowThen === true ? (p as any).canvas?.dualLabels : null} layout={dualLayout((p as any).layout ? { ...(p as any).canvas, __layout: (p as any).layout } : (p as any).canvas, p.media)!} items={p.media} lens={lensOf(p)} place={p.place} hue={p.hue} photos={(p as any).canvas?.photos} look={(p as any).canvas?.dualLook} h={440} onIndex={i => { slide.current = i; }} /> : <Carousel items={p.media} lens={lensOf(p)} place={p.place} hue={p.hue} edit={(p as any).edit} photos={(p as any).canvas?.photos} h={360} sound={inDetail} active={playHere} onIndex={i => { slide.current = i; }} />}{burst ? <View style={s.burstSmall} pointerEvents="none"><Fx on={moTap} kind="pop"><VibeMoji id={7} size={96} /></Fx></View> : null}</View> :
          (p as any).edit?.duetOf && !(p as any).edit?.rendered && (p as any).edit?.duetMediaUrl ? <DuetPlayer post={p} h={440} /> :
          (p as any).mediaKind === 'video' && p.mediaUrl ? <View><VideoClip key={p.mediaUrl} onEnd={inDetail ? () => setEnded(true) : undefined} onError={() => newVideo(p)} uri={mediaUri(p.mediaUrl)!} poster={posterOf(p)} keepPlace edit={(p as any).edit} lens={lensOf(p)} city={p.place} h={440} sound={inDetail} localSound={!inDetail} low active={playHere && (!inDetail || preDone)} />{inDetail && playHere && !preDone ? <PreRollAd near={p.id} h={440} onDone={() => setPreDone(true)} /> : null}{inDetail && ended && !postDone ? <PreRollAd place="video_post" near={p.id} h={440} onDone={() => setPostDone(true)} /> : null}</View> :
          p.mediaUrl && (p as any).canvas?.photos?.[0] ? <EditedMedia uri={mediaUri(p.mediaUrl)!} edit={(p as any).canvas.photos[0]} minAr={0.8}><CanvasText stickers={(p as any).canvas?.stickers} play={playHere} /><CanvasDrawing drawing={(p as any).canvas?.drawing} />{burst ? <View style={s.burstSmall}><Fx on={moTap} kind="pop"><VibeMoji id={7} size={96} /></Fx></View> : null}</EditedMedia> :
          <Media uri={mediaUri(p.mediaUrl)} hue={p.hue} lens={lensOf(p)} city={p.place?.split(',').pop()?.trim()} h={stageFeed ? (p.kind === 'motion' ? 500 : 440) : p.kind === 'motion' ? 420 : 340} fit alt={(p.media as any)?.[0]?.alt} radius={glassFeed ? R.lg : undefined}>
            <CanvasText stickers={(p as any).canvas?.stickers} play={playHere} /><CanvasDrawing drawing={(p as any).canvas?.drawing} />
            {burst ? <View style={s.burstSmall}><Fx on={moTap} kind="pop"><VibeMoji id={7} size={96} /></Fx></View> : null}
            {untouched((p as any).canvas?.stickers, (p as any).canvas?.drawing, (p as any).canvas?.caption, (p as any).edit, lensOf(p)) ? <Look360 uri={mediaUri(p.mediaUrl)} /> : null}
            {p.kind === 'motion' ? <View style={s.playBadge}><Icon name="play" size={16} color="#fff" /><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(12) }}>{compact(p.views)}</Text></View> : null}
            {stageFeed ? <LinearGradient pointerEvents="none" colors={['rgba(5,8,26,0)', 'rgba(5,8,26,0.85)']} style={s.stageVeil}><Text style={s.stageVeilName} numberOfLines={1}>{c.name}</Text>{p.place ? <Text style={s.stageVeilText} numberOfLines={1}>{p.place}</Text> : null}</LinearGradient> : null}
            {p.kind === 'carousel' ? <View style={s.dots}>{Array.from({ length: p.slides ?? 3 }).map((_, i) => <View key={i} style={[s.dot, i === 0 && { backgroundColor: '#fff', width: 16 }]} />)}</View> : null}
          </Media>}
          {p.canvas?.caption ? <View pointerEvents="none" style={[StyleSheet.absoluteFill, { justifyContent: 'center', paddingHorizontal: vsp(18) }]}><Text style={[s.canvasCap, { color: p.canvas.caption.color, marginTop: `${(p.canvas.caption.y - 0.5) * 60}%` as any }]}>{p.canvas.caption.text}</Text></View> : null}
        </Pressable>
      )}
      <WordsUnder post={p} /><SignNote post={p} />
      {p.canvas?.audio ? <CanvasAudio url={p.canvas.audio.url} title={p.canvas.audio.title} /> : null}
      {(p as any).edit?.duetSync ? <DuetScore edit={(p as any).edit} /> : null}
      {inDetail ? mv.viewer : null}{inDetail ? nv.viewer : null}
      {hides('sound') ? null : <SoundChip sound={(p as any).sound} navigation={navigation} />}
      <DishOnPost postId={p.id} has={!!(p as any).canvas?.dish} />
      {hides('products') ? null : <ProductTags postId={p.id} count={((p as any).canvas?.products ?? []).length} navigation={navigation} by={{ id: p.by, name: c.name, mine: p.by === 'me' || !!p.mine }} />}
      {inDetail ? <OnPost post={p} mine={p.by === 'me' || !!p.mine} navigation={navigation} /> : null}{/* ideas26 #5 and #6: other voices, ask the shop (OFF) */}
      {inDetail && !(p as any).canvas?.repostOf ? <WorthItLine postId={p.id} mine={p.by === 'me'} navigation={navigation} /> : null}
      <View style={{ flexDirection: 'row', alignItems: 'center', ...(lc ? { gap: tight ? S.sm : S.md, paddingHorizontal: S.md, paddingTop: S.sm, minHeight: LOOK.actionRow } : { gap: tight ? 9 : 14, paddingHorizontal: tight ? 12 : 14, paddingTop: S.sm }) }}>
        {canLike(p) ? <Pressable accessibilityRole="button" onPress={() => feels ? (setPick(false), st.react(p.id, mine ?? 'heart')) : setPick(!pick)} onLongPress={() => setPick(true)} {...(feels ? feelWays(() => setPick(true), mine) : null)} hitSlop={{ top: 10, bottom: 10, left: 5, right: 5 }} accessibilityLabel={$t("app.screens.Social.react", "React")} style={{ flexDirection: 'row', alignItems: 'center', gap: 6, minHeight: 44, minWidth: 44, justifyContent: 'center' }}>
          <Fx on={mine ? moLike : moUnlike} kind={mine ? 'pop' : 'drop'} changesOnly trigger={mine ?? ''}>{mine ? isFeel(mine) ? <FeelFace k={mine} size={26} /> : <VibeMoji id={reactionMoji(mine)} size={24} /> : <MarkOr id="VL_SOCIAL_LIKE" size={24} state={mine ? 'active' : undefined}><Icon name="heart" size={24} /></MarkOr>}</Fx>
          <Text style={{ fontWeight: '700', fontSize: lc ? LOOK.count + 1 : undefined, color: C.ink }}>{bare ? '' : reactionText(p, compact)}</Text>
        </Pressable> : null}
        <Pressable accessibilityRole="button" onPress={() => online() ? navigation.navigate('Comments', { id: p.id }) : undefined} hitSlop={{ top: 10, bottom: 10, left: 5, right: 5 }} accessibilityLabel={`${$t("app.screens.Social.comments", "Comments")}${bare ? '' : `, ${p.comments.length}`}`} style={{ flexDirection: 'row', alignItems: 'center', gap: 6, minHeight: 44, minWidth: 44, justifyContent: 'center' }}><MarkOr id="VL_SOCIAL_COMMENT" size={24}><Icon name="comment" size={24} /></MarkOr><Ev motionKey="glow.r72_glow_feed_comment_count_tick" kind="pop" trigger={p.comments.length}><Text style={{ fontWeight: '700', fontSize: lc ? LOOK.count + 1 : undefined, color: C.ink }}>{bare ? '' : p.comments.length}</Text></Ev></Pressable>
        <Pressable accessibilityRole="button" onPress={() => { if (simpleShare && online()) { navigation.navigate('ShareToChat', { type: 'post', id: p.id, title: p.text, from: 'glow' }); return; } st.share(p.id); setSharedTap(n => n + 1); if (qrOn) navigation.navigate('PostQr', { id: p.id, text: p.text ?? '' }); else shareOutside(p); }} hitSlop={{ top: 10, bottom: 10, left: 5, right: 5 }} accessibilityLabel={$t("app.screens.Social.share", "Share")} style={{ flexDirection: 'row', alignItems: 'center', gap: 6, minHeight: 44, minWidth: 44, justifyContent: 'center' }}><Fx on={moShare} kind="slide" changesOnly trigger={sharedTap}><MarkOr id="VL_SOCIAL_SHARE" size={24}><Icon name="send" size={24} /></MarkOr></Fx><Text style={{ fontWeight: '700', fontSize: lc ? LOOK.count + 1 : undefined, color: C.ink }}>{bare ? '' : p.shares}</Text></Pressable>
        <View style={{ flex: 1 }} />
        {p2c && !simpleShare ? <Pressable accessibilityRole="button" onPress={() => navigation.navigate('ShareToChat', { type: 'post', id: p.id, title: p.text })} onLongPress={() => { hushIsOpen().then(open => { const last = hopChat(chat.convsSorted(), x => shownChat(vaultNow(), x), feature('chatLock'), open); return last ? chat.share(last.id, 'post', p.id).then(() => setHop(`Sent to ${last.title}`)) : navigation.navigate('ShareToChat', { type: 'post', id: p.id, title: p.text }); }).catch(() => {}); }} accessibilityLabel={$t("app.screens.Social.send_to_chat_long_press_hop_share_to_you", "Send to chat (long-press: Hop Share to your latest chat)")} hitSlop={{ top: 10, bottom: 10, left: 5, right: 5 }} style={{ marginRight: lc ? (tight ? S.xs : S.sm) : tight ? 4 : 12, minHeight: 44, minWidth: 44, alignItems: 'center', justifyContent: 'center' }}><Icon name="chat" size={24} color={C.violet} /></Pressable> : null}
        <Pressable accessibilityRole="button" onPress={() => st.save(p.id)} onLongPress={() => online() && screenSectionOn('SaveStack', useConfig.getState().cfg.features as any) && navigation.navigate('Saved', { add: p.id })} accessibilityLabel={$t("app.screens.Social.save_long_press_for_save_stack", "Save (long-press for Save Stack)")} accessibilityState={{ selected: st.saved.includes(p.id) }} hitSlop={{ top: 10, bottom: 10, left: 5, right: 5 }} style={{ minHeight: 44, minWidth: 44, alignItems: 'center', justifyContent: 'center' }}><Fx on={moSave} kind="pop" changesOnly trigger={st.saved.includes(p.id)}><MarkOr id="VL_SOCIAL_SAVE" size={24} state={st.saved.includes(p.id) ? 'active' : undefined}><Icon name="bookmark" size={24} color={st.saved.includes(p.id) ? C.violet : C.ink} /></MarkOr></Fx></Pressable>
      </View>
      <ReactionSheet kind="vibe" open={lib} onClose={() => setLib(false)} onPick={id => { st.react(p.id, `m${id}`); setPick(false); }} />
      {!hides('reactionsStrip') && reactionsShown(p) && Object.keys(p.reactions).some(k => k.startsWith('m') && p.reactions[k] > 0) ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, paddingHorizontal: vsp(14), paddingTop: S.sm }}>{Object.entries(p.reactions).filter(([k, n]) => k.startsWith('m') && n > 0).slice(0, 8).map(([k, n]) => <View key={k} style={{ flexDirection: 'row', alignItems: 'center', backgroundColor: C.bg, borderRadius: R.pill, paddingRight: vsp(6) }}><VibeMoji id={Number(k.slice(1))} size={22} /><Text style={{ fontSize: vfs(11), fontWeight: '700', color: C.ink }}>{n}</Text></View>)}</View> : null}
      {!hides('reactionsStrip') && reactionsShown(p) ? <FeelStrip of={p.reactions} /> : null}
      {(p as any).poll ? (
        <View style={{ marginHorizontal: 14, marginTop: 10, padding: vsp(10), borderRadius: 14, backgroundColor: C.bg }}>
          <Text style={{ fontWeight: '700', marginBottom: 6, color: C.ink }}>{(p as any).poll.q}</Text>
          <TwoSides poll={(p as any).poll} onVote={vote} busy={voting !== null}>{(p as any).poll.options.map((o: any, i: number) => { const tot = (p as any).poll.options.reduce((a: number, x: any) => a + (x.votes || 0), 0) || 1; return (
            <Pressable accessibilityRole="button" key={i} onPress={() => vote(i)} disabled={voting !== null} accessibilityState={{ busy: voting === i, disabled: voting !== null, selected: (p as any).poll.myVote === i }} style={{ opacity: voting !== null && voting !== i ? 0.6 : 1, minHeight: 44, paddingVertical: S.xs, borderRadius: R.sm, marginTop: 5, overflow: 'hidden', backgroundColor: C.surface, justifyContent: 'center', paddingHorizontal: vsp(10) }} accessibilityLabel={`Vote ${o.text}, ${o.votes || 0}`}>
              <View style={{ position: 'absolute', left: 0, top: 0, bottom: 0, width: `${((o.votes || 0) / tot) * 100}%`, backgroundColor: C.violetSoft }} />
              <Fx on={moPoll} kind="pop" changesOnly trigger={(p as any).poll.myVote === i}><Text style={{ fontWeight: '700', color: C.ink }}>{voting === i ? '… ' : (p as any).poll.myVote === i ? <><SkyGlyph name="check" off="✓" size={14} /> </> : ''}{o.text} · {o.votes || 0}{quizWord((p as any).poll, i)}</Text></Fx>
            </Pressable>); })}</TwoSides>
          <QuizSays poll={(p as any).poll} mine={!!p.mine || p.by === 'me'} ink={C.ink} />
        </View>) : null}
      {inDetail ? <PostDoors p={p} author={c?.name} vote={vote} /> : null}
      {pick && feels ? <FeelDial mine={mine} count={k => (bare ? '' : oneCount(p, k))} onPick={k => { st.react(p.id, k); setPick(false); }} onMore={() => setLib(true)} /> : pick ? (
        <View style={s.picker}>{offered(REACTIONS, hiddenMojis, [REACTIONS[0].id]).filter(r => quickPicks(useConfig.getState().cfg.defaults?.glow?.reactions).includes(r)).map(r => (
          <Pressable accessibilityRole="button" key={r.key} onPress={() => { st.react(p.id, r.key); setPick(false); }} style={[s.pickItem, mine === r.key && { backgroundColor: C.violetSoft }]} accessibilityLabel={r.label}>
            <VibeMoji id={r.id} size={34} /><Text style={{ fontSize: vfs(9), fontWeight: '700', color: C.inkSoft }}>{bare ? '' : oneCount(p, r.key)}</Text>
          </Pressable>))}
          <Pressable accessibilityRole="button" onPress={() => setLib(true)} style={s.pickItem} accessibilityLabel={$t("app.screens.Social.more_reactions", "More reactions")}><View style={{ width: 34, height: 34, borderRadius: 12, backgroundColor: C.violetSoft, alignItems: 'center', justifyContent: 'center' }}><Icon name="plus" size={18} color={C.violet} /></View><Text style={{ fontSize: vfs(9), fontWeight: '700', color: C.inkSoft }}>1000</Text></Pressable></View>
      ) : null}
      {hop ? <Text style={{ paddingHorizontal: vsp(14), paddingTop: vsp(6), color: noGreen('#0D795C'), fontWeight: '700' }}>{$t("app.screens.Social.hop_share", "Hop Share ·")} {hop}</Text> : null}
      {oops ? <Text style={{ paddingHorizontal: vsp(14), paddingTop: vsp(6), color: C.danger, fontWeight: '700' }} accessibilityLiveRegion="polite">{oops}</Text> : null}
      {(p as any).frame ? <View accessibilityLabel={(p as any).frame.name} style={{ marginHorizontal: vsp(14), marginTop: S.sm, height: 6, borderRadius: 3, backgroundColor: (p as any).frame.colors?.accent || (p as any).frame.colors?.violet || C.tangerine }} /> : null}{p.kind !== 'thought' ? <Text selectable={copyOn} style={{ paddingHorizontal: vsp(14), paddingTop: S.sm, lineHeight: 20, color: C.ink }}><Text style={{ fontWeight: '700', color: C.ink }}>{c.handle}{p.collab ? ` × ${p.collab}` : ''} </Text><MojiInline s={(p as any).captionShown ?? p.text ?? ''} size={18} /></Text> : null}
      {(p as any).canvas?.tripStory ? <View style={{ paddingVertical: vsp(8) }}><TripStoryView ts={(p as any).canvas.tripStory} /><TripCards ts={(p as any).canvas.tripStory} /></View> : null}
      <View style={{ paddingHorizontal: vsp(14) }}><LinkBar p={p} /></View>{/* owner 21 Dec: the website line sits under the caption, like a video description link */}
      {p.sound || (p.lat != null && p.lng != null) || p.audience === 'circle' || p.audience === 'chosen' || placeRow ? (
        <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 6, paddingHorizontal: vsp(14), paddingTop: S.xs }}>{/* owner 29 Dec: the place and OPEN MAP share this line */}
          {p.sound && !hides('sound') ? <Tag label={`SOUND · ${p.sound}`} color={C.pink} bg={C.pinkSoft} /> : null}
          {p.audience === 'chosen' ? <Tag label={$t("app.screens.Social.chosen_people", "CHOSEN PEOPLE")} color={noGreen('#0D795C')} bg={noGreenSoft(C.mintSoft)} /> : null}
          {p.audience === 'circle' ? <Tag label={$t("app.screens.Social.circle_only", "CIRCLE ONLY")} color={noGreen('#0D795C')} bg={noGreenSoft(C.mintSoft)} /> : null}
          {placeRow ? <PlaceStrip p={p} navigation={navigation} inline /> : null}
          {p.lat != null && p.lng != null ? <OpenMapTag lat={p.lat} lng={p.lng} navigation={navigation} /> : null}
        </View>) : null}
      {p.comments.filter(x => x.moji != null || x.mediaUrl || x.text?.trim()).slice(-2).map((x, i) => {
        // Rich Replies (#STUDIO-014): a VibeMoji or photo comment has empty text — show the moji / a photo chip instead of a bare handle
        const moji = x.moji ?? parseSticker(x.text)?.id;
        if (moji != null || x.mediaUrl) return <View key={i} style={{ flexDirection: 'row', alignItems: 'center', gap: 6, paddingHorizontal: vsp(14), paddingTop: S.xs }}><Text style={{ flexShrink: 1, fontWeight: '700', color: C.ink }}>{creator(x.by, p.authors).handle}</Text>{moji != null ? <VibeMoji id={moji} size={28} /> : null}{x.mediaUrl ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.xs }}><Icon name="image" size={14} color={C.inkSoft} /><Text style={{ color: C.inkSoft }}>{$t("app.screens.Social.photo_reply", "photo reply")}</Text></View> : null}{x.text?.trim() && !parseSticker(x.text) ? <Text style={{ color: C.inkSoft, flexShrink: 1 }} numberOfLines={1}>{x.text}</Text> : null}</View>;
        return <Text key={i} style={{ paddingHorizontal: vsp(14), paddingTop: S.xs, color: C.inkSoft }}><Text style={{ fontWeight: '700', color: C.ink }}>{creator(x.by, p.authors).handle} </Text><Folded folded={(x as any).folded}><MojiInline s={x.text} size={18} /></Folded></Text>;
      })}
      {plainCard ? <View style={{ height: S.md }} /> : <><View style={{ paddingHorizontal: vsp(10) }}><SuggestBar text={cm} kind="vibe" f={mf} onPick={m => { const was = cm; st.comment(p.id, stickerToken('vibe', m), () => setCm(now => now || was)); setCm(''); }} /></View>
      {!canComment(p) ? <Text style={[T.small, { padding: S.md }]} accessibilityRole="text">{COMMENTS_OFF}</Text> : <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, padding: S.md }}>
        <TextInput keyboardAppearance={keyboardLook('social')} value={toBox(cm)} onChangeText={v => setCm(fromBox(v))} onSelectionChange={mf.onSelectionChange} onFocus={() => mf.setOpen(false)} placeholder={$t("app.screens.Social.add_a_comment", "Add a comment…")} accessibilityLabel={$t("app.screens.Social.add_a_comment", "Add a comment…")} placeholderTextColor={C.inkSoft} style={s.cIn} />
        <MojiKeyButton f={mf} />
        <Pressable accessibilityRole="button" onPress={() => { const t = cm.trim(); if (t) { st.comment(p.id, t, () => setCm(now => now || t)); setCm(''); } }} accessibilityLabel={$t("app.screens.Social.post_comment", "Post comment")} style={TAP44}><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.screens.Social.post", "Post")}</Text></Pressable>
      </View>}
      <MojiKeyboard f={mf} /></>}
    </Card>
  );
}

const FEEDS = ['For You', 'Circle', 'Trending', 'Fresh', 'Mood', 'Interests', 'Topics'] as const;
const greeting = () => { const h = new Date().getHours(); return h < 5 ? 'Up late' : h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening'; };
const GLASS_SCRIM = 'rgba(10,12,30,0.78)';
function HomeBg() {
  const v = useHomeWallpaper(x => x.value); const may = useConfig(x => x.cfg.appearance?.wallpapers?.home === true);   // only when the admin turned it on (owner, 15 Dec)
  const glass = useSkyline('glow')?.glass;
  if (!may) return null;
  const wp = v.startsWith('personal:') ? <Wallpaper mod="social" value={v} url={v.slice(9)} /> : <Wallpaper mod="social" value={v} />;
  // vl7 22 Dec: in glass a light picture behind the frosted cards made text faint; GLASS_SCRIM keeps white and soft text at 4.5:1 over pure white
  return glass ? <View style={StyleSheet.absoluteFill} pointerEvents="none">{wp}<View style={[StyleSheet.absoluteFill, { backgroundColor: GLASS_SCRIM }]} /></View> : wp;
}
/** R110 layouts: the Tiles design draws the Glow feed as a two-column grid of square tiles (photo or words); a tap opens the Drop. */
/** vl1/vl3 20 Dec (first-scroll jank): a grid tile draws its picture only near the screen; the first 8 draw at once, the rest once their place is known */
function TileMedia({ near, id, first, children }: { near?: ReturnType<typeof nearScreen>; id: string; first: boolean; children: React.ReactNode }) {
  const show = React.useSyncExternalStore(near ? near.sub : NOSUB, () => !near ? true : near.boxes[id] ? near.close(id) : first, () => true);
  return show ? <>{children}</> : <View style={{ flex: 1, backgroundColor: C.surface }} />;
}
const NOSUB = () => () => {}; const NEAR_OF = new WeakMap<object, ReturnType<typeof nearScreen>>();   // the grid finds its feed's watcher from the boxes it already gets
function TileGrid({ posts, navigation, cuAt, catchUp, boxes }: { posts: Post[]; navigation: any; cuAt: number; catchUp: React.ReactNode; boxes: React.MutableRefObject<Record<string, { y: number; h: number }>> }) {
  // Same events as today's list (vibeloop6 read): view pings (each tile's box, offset by the grid's own place on the screen),
  // the catch-up line before the first older Drop, and the in-feed promo/ad slots after the 1st and 3rd Drop, full width.
  const blocked = useSocial(x => x.blocked);   // blocked people's tiles are not drawn; the slots stay, so the catch-up line and ads keep their places (as PostCard does)
  // The full-width slots come after a whole row of drawn tiles, so they never leave a hole beside a tile.
  const drawn = posts.filter(p => !isGone(blocked, p)); const row = (n: number) => (drawn[n] ?? drawn[drawn.length - 1] ?? posts[0])?.id; const promoAt = row(1), adAt = posts.length > 2 ? row(3) : null;
  const near = NEAR_OF.get(boxes.current); const gy = React.useRef(0); const at = React.useRef<Record<string, { y: number; h: number }>>({});
  const push = () => { for (const [id, b] of Object.entries(at.current)) boxes.current[id] = { y: gy.current + b.y, h: b.h }; };
  return <View onLayout={e => { gy.current = e.nativeEvent.layout.y; push(); }} style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, justifyContent: 'space-between' }}>
    {posts.map((p, i) => { const c = creator(p.by, p.authors); const m0 = p.media?.[0] as any; const clip = (p as any).mediaKind === 'video' || p.kind === 'motion'; const uri = clip ? posterOf(p) : mediaUri(p.mediaUrl ?? (typeof m0 === 'string' ? m0 : m0?.url) ?? null), pic = clip || !!uri;      // a video shows its cover: a video file is no picture, its tile stayed dark
      return <React.Fragment key={p.id}>{i === cuAt ? <View style={{ width: '100%' }}>{catchUp}</View> : null}{isGone(blocked, p) ? null : <Pressable onLayout={e => { at.current[p.id] = { y: e.nativeEvent.layout.y, h: e.nativeEvent.layout.height }; push(); }} onPress={() => navigation.navigate('PostDetail', { id: p.id })} accessibilityRole="button" accessibilityLabel={`${c.name}: ${p.text ?? ''}`}
        style={{ width: '47%', aspectRatio: 1, borderRadius: R.lg, overflow: 'hidden', backgroundColor: C.surface }}>
        {pic ? <TileMedia near={near} id={p.id} first={i < 8}><Media uri={uri} hue={p.hue} lens={lensOf(p)} h={tileSide()} /></TileMedia> : <View style={{ flex: 1, padding: S.md, justifyContent: 'center' }}><Text style={[T.h3, { color: C.ink }]} numberOfLines={5}><MojiInline s={p.text ?? ''} /></Text></View>}
        {pic ? <LinearGradient pointerEvents="none" colors={['rgba(5,8,26,0)', 'rgba(5,8,26,0.8)']} style={{ position: 'absolute', left: 0, right: 0, bottom: 0, padding: vsp(10), paddingTop: vsp(28) }}>
          <Text style={{ color: '#fff', fontWeight: '800' }} numberOfLines={1}>{c.name}</Text>{p.text ? <Text style={{ color: 'rgba(255,255,255,0.85)', fontSize: vfs(12) }} numberOfLines={1}><MojiInline s={p.text} size={12} /></Text> : null}</LinearGradient> : null}
        {clip ? <View style={{ position: 'absolute', top: 8, right: 8 }}><Icon name="play" size={16} color="#fff" /></View> : null}
      </Pressable>}{p.id === promoAt ? <View style={{ width: '100%' }}><PromoSlot placement="feed" /></View> : null}{p.id === adAt ? <View style={{ width: '100%' }}><SponsoredCard place="feed" near={p.id} /></View> : null}</React.Fragment>; })}
  </View>;
}

function Placed({ near, id, children }: { near: ReturnType<typeof nearScreen>; id: string; children: React.ReactNode }) {
  const at = React.useSyncExternalStore(near.sub, () => near.of(id), () => near.of(id));
  // vl2 20 Dec (out of memory on the realme): a card far off the screen keeps only its height; its pictures, icons and player are let go
  const b = near.boxes[id]; const keep = React.useSyncExternalStore(near.sub, () => near.close(id), () => near.close(id));
  if (b && b.h > 0 && !keep) return <View style={{ height: b.h }} />;
  return <ClipPlace.Provider value={at}>{children}</ClipPlace.Provider>;
}
export function Home({ navigation }: any) {
  const winW = usePageWindow().width;
  useLiveSync();
  bootMark('homeRender'); if (useSocial.getState().posts.length) bootMark('feedPosts');
  const stPosts = useSocial(x => x.posts), stFollowing = useSocial(x => x.following), stBlocked = useSocial(x => x.blocked); const st = React.useMemo(() => ({ posts: stPosts, following: stFollowing, blocked: stBlocked }), [stPosts, stFollowing, stBlocked]);   // speed: Home redraws only for posts, follows and blocks, not every like or view
  const tr = useT(); const simple = useSimple();   // simple mode: stories and posts, nothing else; the rest is in Profile > Tools
  const own = useOwn();   // LoopVib names and places (OFF): greeting, story tiles, catch me up, one large picture and two beside it
  const [feed, setFeed] = useState<(typeof FEEDS)[number]>('For You');
  // Audit-A G9 catch-up line (OFF by default): previous visit time for this account, read once per screen visit.
  const acctId = useSession(x => x.activeId) ?? ''; const arrangeOn = useSwitch('homeArrange'); const homeLayout = useHomeLayout(acctId); const [since, setSince] = useState<number | null>(null); const [cuOff, setCuOff] = useState(true);
  useEffect(() => { if (!acctId) return; void askSetup(); takeLastVisit(acctId).then(setSince); catchUpUserOff(acctId).then(setCuOff); }, [acctId]);
  const cuFeature = useConfig(c => (c.cfg.features as any).catchUp === true);
  const [moodPicked, setMood] = useState('Funny'); const moods = useMoods(), mood = moodFor(moods, moodPicked); const [interest, setInterest] = useState('Food');
  const { toast: topicToast, show } = useToast();
  const visible = st.posts.filter(p => !st.blocked.includes(p.by));
  // Older Drops page in from the server (/feed?mode=fresh) beyond what /bootstrap carries. null = no more pages, -1 = loading.
  const [more, setMore] = useState<number | null>(0);
  const loadMore = () => { const at = more ?? 0; setMore(-1); apiCall<any>('GET', `/feed?mode=fresh&cursor=${Math.max(at, st.posts.length)}`).then(r => {
    useSocial.setState(x => ({ posts: [...x.posts, ...(r.items ?? []).filter((p: any) => !x.posts.some(q => q.id === p.id))] })); setMore(r.nextCursor ?? null); }).catch(() => setMore(at)); };
  // Server-driven tabs: each tab is its own ranked page from /feed?mode=… (admin decides which tabs exist).
  const MODE: Record<string, string> = { 'For You': 'foryou', Circle: 'circle', Trending: 'trending', Fresh: 'fresh', Mood: 'mood', Interests: 'interests', Topics: 'topics' };
  const LEGACY: Record<string, string> = { following: 'circle', nearby: 'trending' };
  const allowed = useConfig(c => c.cfg.defaults?.glow?.feedTabs);
  // Topics is its own section (features.topicFollow), not one of the admin's stream tabs; it needs the server (no offline copy).
  const topicsOn = useConfig(c => c.cfg.features.topicFollow === true) && online(); const [topicsRev, setTopicsRev] = useState(0);
  const latestOn = useConfig(c => c.cfg.features.feedLatest === true);   // owner 19 Dec: 'Latest first' (time order) next to For you; OFF by default
  const tabs0 = FEEDS.filter(f => f === 'Topics' ? topicsOn : f === 'Mood' && !moods.length ? false : !allowed?.length || allowed.map(t => (LEGACY[t] ?? t).toLowerCase()).includes(MODE[f]));
  const tabs = latestOn && tabs0.includes('Fresh') ? [tabs0[0], 'Fresh' as typeof tabs0[number], ...tabs0.slice(1).filter(f => f !== 'Fresh')] : tabs0;
  useEffect(() => { if (tabs.length && (simple && !own ? feed !== tabs[0] : !tabs.includes(feed))) setFeed(tabs[0]); }, [tabs.join(), simple, own]);
  const [srv, setSrv] = useState<{ key: string; items: Post[]; next: string | number | null; loading: boolean; err?: string }>({ key: '', items: [], next: null, loading: false });
  const v2 = React.useRef(true);  // ranked keyset feed (/feed/v2); falls back to the offset /feed on older servers
  const tag = feed === 'Mood' ? mood : feed === 'Interests' ? interest : '';
  const key = `${feed}|${tag}|${feed === 'Topics' ? topicsRev : ''}`;
  const keyNow = React.useRef(key); keyNow.current = key;
  const fetchTab = (cursor: string | number | null = null): void => {
    if (!cursor) dropBoosts('feed');
    const tagQ = tag ? `&tag=${encodeURIComponent(tag)}` : '';
    const q = v2.current && feed !== 'Topics' ? `/feed/v2?mode=${MODE[feed]}${tagQ}${cursor ? `&cursor=${encodeURIComponent(String(cursor))}` : ''}` : `/feed?mode=${MODE[feed]}${tagQ}&cursor=${encodeURIComponent(String(cursor ?? 0))}`;
    setSrv(x => ({ ...x, key, loading: true, err: undefined, ...(cursor || x.key === key ? {} : { items: [] }) }));      // the same tab asked again keeps its posts until the new ones are here
    apiCall<any>('GET', q).then(r => { if (keyNow.current === key) rememberBoosts('feed', r.items, !cursor); setSrv(x => x.key !== key ? x : { key, items: cursor ? [...x.items, ...r.items.filter((p: any) => !x.items.some(q2 => q2.id === p.id))] : r.items ?? [], next: (v2.current ? r.next : r.nextCursor) ?? null, loading: false }); })
      .catch(e => { if (v2.current && e?.status === 404) { v2.current = false; return fetchTab(null); } if (keyNow.current === key) dropBoosts('feed'); setSrv(x => x.key !== key ? x : { ...x, loading: false, err: e.message, closed: e?.status === 403 }); });
  };
  // Infinite scroll + view pings: the Screen reports scroll position; cards report their position via onLayout.
  const [near] = useState(() => { const n = nearScreen(Dimensions.get('window').height); NEAR_OF.set(n.boxes, n); return n; }); const boxes = React.useRef(near.boxes); const seen = React.useRef<Set<string>>(new Set());
  useEffect(() => { const a = navigation?.addListener?.('focus', () => near.look(true)); const b = navigation?.addListener?.('blur', () => near.look(false)); return () => { a?.(); b?.(); }; }, [navigation]);
  const onScrollY = (y: number, vh: number) => {
    near.scroll(y, vh);
    const now = new Set<string>();
    for (const [id, b] of Object.entries(boxes.current)) { const top = Math.max(b.y, y), bot = Math.min(b.y + b.h, y + vh); if (bot - top >= Math.min(b.h, vh) * 0.5) now.add(id); }
    for (const id of now) if (!seen.current.has(id)) viewStart(id, 'feed');
    for (const id of seen.current) if (!now.has(id)) viewEnd(id);
    seen.current = now;
  };
  useEffect(() => () => { for (const id of seen.current) viewEnd(id); flushViews(); seen.current = new Set(); }, [key]);
  const [cap, setCap] = React.useState(8); React.useEffect(() => setCap(8), [key]);   // speed: draw the first 8 cards, 8 more as the end nears (same cards, same order)
  const endReached = () => { if (cap < rows.length) { setCap(c => c + 8); return; } if (online() && srv.key === key && !srv.err && srv.next != null && !srv.loading) fetchTab(srv.next); else if (!(online() && srv.key === key && !srv.err) && online() && more !== null && more !== -1) loadMore(); };
  const isOn = online(); useEffect(() => { if (isOn) fetchTab(null); }, [key, isOn]);
  // Topics: an empty page with a cursor means "nothing in this slice yet" — keep asking a few times, then offer Load more
  const autoTries = React.useRef(0); useEffect(() => { autoTries.current = 0; }, [key]);
  useEffect(() => { if (feed === 'Topics' && srv.key === key && !srv.loading && !srv.err && autoMore(srv.items.length, srv.next, autoTries.current)) { autoTries.current += 1; fetchTab(srv.next); } }, [srv]);
  const score = (p: Post) => Object.values(p.reactions).reduce((a, b) => a + b, 0) + p.shares * 3;
  const local = feed === 'Circle' ? visible.filter(p => st.following.includes(p.by) || p.by === 'me') : feed === 'Trending' ? [...visible].sort((a, b) => score(b) - score(a))
    : feed === 'Fresh' ? [...visible].sort((a, b) => b.at - a.at) : feed === 'Mood' ? visible.filter(p => p.mood === mood) : feed === 'Interests' ? visible.filter(p => p.interest === interest) : feed === 'Topics' ? []
    : [...visible].sort((a, b) => (st.following.includes(b.by) ? 1 : 0) - (st.following.includes(a.by) ? 1 : 0) || b.at - a.at);
  const asked = srv.key === key, live = isOn && !(asked && srv.err), waiting = live && (!asked || srv.loading);      // the first picture of a tab waits too: the phone's own posts stood there for a moment and were wiped
  const sparkOn = (useConfig(c => (c.cfg as any).addons?.glow?.dailySpark)) !== false;
  const [spark, setSpark] = useState<{ question: string; answered: boolean; total: number } | null>(null);
  useEffect(() => { if (sparkOn && !simple && online()) apiCall<any>('GET', '/addons/spark').then(setSpark).catch(() => {}); }, [sparkOn, simple]);
  // live posts carry the same shape as /bootstrap posts; re-read from the store when present so likes/saves stay in sync
  const removedMap = useRemoved(x => x.map); const backTick = useRemoved(x => x.tick); const firstTick = React.useRef(backTick);
  useEffect(() => { if (backTick !== firstTick.current && online()) fetchTab(null); firstTick.current = backTick; }, [backTick]);  // Undo after a refresh: the list on screen no longer has that Drop
  const seenSkipOn = useSwitch('seenSkip'), seenSkipMine = useSeenSkip(); const skipSeen = seenSkipOn && seenSkipMine;   // owner 21 Dec ideas: skip what I've seen (seenSkip OFF, then each person turns it on)
  const list0 = live ? feedList(asked ? srv.items : [], st.posts, removedMap, st.blocked) : local; const list = skipSeen ? list0.filter(p => !seenBefore(p.id)) : list0;
  const look = useHomeLook(layoutFor(design()).feed === 'tile'), tileFeed = look.grid;   // W9: the person's own choice, else the design's
  const eleven = partOf('feed');   // the eleven designs lay the Drops out their own way; the lists, tabs and counts above stay the same
  const catchUpLine = <View accessibilityRole="header" style={{ alignItems: 'center', paddingVertical: S.lg, gap: S.xs, paddingHorizontal: S.lg }}><Icon name="check" size={22} color={C.violet} /><Text style={[T.h3, { textAlign: 'center' }]}>{$t("app.screens.Social.all_caught_up", "You're all caught up")}</Text><Tagline place="caughtup" /><Text style={[T.small, { textAlign: 'center' }]}>{$t("app.screens.Social.caught_up_sub", "You've seen the new Drops since your last visit")}</Text><Pressable onPress={() => { setCuOff(true); hideCatchUp(acctId); }} accessibilityRole="button" style={{ minHeight: 44, justifyContent: 'center' }}><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.screens.Social.dont_show_this_line", "Don't show this line")}</Text></Pressable></View>;   // R110 layouts: Tiles = a grid; design off = today's list
  const showMosaic = own && feed === tabs[0] && !(isEleven(eleven) && !simple); const mosaic = homeMosaic(showMosaic ? list.filter(p => !(p as any).earlyAccess?.locked) : []);   // locked posts stay cards
  const rows = showMosaic && mosaic.big.length ? list.filter(p => !mosaic.big.some(b => b.id === p.id)) : list;
  const cuAt = feed === 'Circle' && catchUpOn({ catchUp: cuFeature }, cuOff) ? catchUpIndex(rows, since) : -1;
  // Continuous watch (features.mediaViewer): tap a video, then keep going up and down through this feed's videos.
  const nvOn = useViewerOn(); const [watch, setWatch] = useState<{ id: string; index: number; video?: boolean } | null>(null); const [hidden, setHidden] = useState<Hidden>({ posts: [], authors: [] });
  const hideCard = React.useCallback((p: Post, reason: string | null) => setHidden(h => hide(h, p, reason)), []);   // stable, so the rows (memo) are not redrawn
  // a page that failed to load must not swap the list under the viewer, so it keeps to what this tab has already loaded
  const stream = watch ? watchList(online() && srv.key === key && srv.items.length ? feedList(srv.items, st.posts, removedMap, st.blocked) : list, hidden, x => mediaUri(x)!) : [];
  const openWatch = React.useCallback((p: Post, index: number) => { for (const id of seen.current) viewEnd(id); setWatch({ id: p.id, index, video: videoPost(p) }); }, []);   // the cards behind are not being watched; a video opens here whatever the viewer switch says (owner 29 Dec)
  const closeWatch = () => { setWatch(null); for (const id of seen.current) viewStart(id, 'feed'); };
  useEffect(() => navigation?.addListener?.('blur', () => setWatch(null)), [navigation]);   // a call or a notice opened another screen: never stay above it
  const me = useSession(x => x.accounts.find(a => a.id === x.activeId)); const countVault = useVaultForCounts(); const unread = useStore(x => unreadNotices(x.notices as any, countVault));   // the same count the Notifications page shows
  const glowMsgs = useConfig(x => (x.cfg.features as any)?.glowMessages === true); const msgUnread = useInboxUnread('glow');
  const simpleShell = useSimple(); const both = usePulse();   /* the one count for the whole app (lib/counts) */ const msgsOn = useConfig(x => x.cfg.modules.chat !== false);
  const menuN = useTopCount(); const msgBtn = simpleShell && msgsOn ? 1 : 0;
  const skyHome = useSkyline('glow');   // R190: Skyline draws the Daily Spark mark as an icon tile (no green art)
  const plain = usePlain();   // curated #048: no stat strip or Daily Spark card on the home page (both stay in Control Room and Extras)
  const [week, setWeek] = useState<any>(null);  // real numbers only: /me/creator/analytics (hidden when offline or unavailable)
  const posted = st.posts.some(p => p.by === 'me');      // the week's views are asked only for somebody who has posted: for everybody else it was five server questions on every Home for a card of zeros
  useEffect(() => { if (online() && !simple && posted) apiCall<any>('GET', '/me/creator/analytics?days=7').then(setWeek).catch(() => setWeek(null)); else setWeek(null); }, [simple, posted]);
  // The parts above the Drops. Today's look keeps its order; the eleven designs put some first and let the rest follow the first Drops, so nothing is missing.
  const home = isEleven(eleven) ? ELEVEN[eleven].home : null; const pal = { main: C.violet, ink: C.ink, line: C.line, surface: C.surface };
  const arranged = arrange(arrangeOn ? homeLayout : null);   // 26 Dec: Arrange Home (homeArrange OFF = today's order)
  const helloSub = `${unread ? `${many(unread, $t('app.screens.Social.n_notes_1', '{n} new notification'), $t('app.screens.Social.n_notes', '{n} new notifications'))} · ` : ''}${week ? $t('app.screens.Social.week_views', '{n} views on your posts this week').replace('{n}', compact(week.totals.views)) : $t('app.screens.Social.share_today', 'Share a post, story or video today')}`;
  const skyHere = useSkyIn('home');   // 26 Dec: the live sky behind the greeting (liveSky OFF = today's greeting)
  const bits: Record<HomePart, React.ReactNode> = {
    quick: <QuickTapBar navigation={navigation} />,
    hello: skyHere ? <LiveSkyCard where="home" title={`${greeting()}, ${(me?.name ?? 'there').split(' ')[0]}`} sub={helloSub} /> : <View style={home?.box?.(pal)}><Text style={[s.hello, home?.hello, home && { fontFamily: home.hello.fontFamily ? headFont(eleven) : undefined }]} accessibilityRole="header">{greeting()}, {(me?.name ?? 'there').split(' ')[0]}</Text>
      <Text style={[T.small, { marginBottom: home ? 0 : S.md }, home && { marginTop: 6, textAlign: home.hello.textAlign }, home?.light && { color: 'rgba(255,255,255,0.9)' }, (home?.hello.color === '#2A1657') && { color: '#2A1657' }]}>{helloSub}</Text></View>,
    stats: <>{feature('brandDrops') ? <BrandDropsRail navigation={navigation} /> : null}{week && !plain ? <Pressable onPress={() => navigation.navigate('CreatorInsights')} accessibilityRole="button" accessibilityLabel={$t("app.screens.Social.open_creator_insights", "Open creator insights")}>
        <StatStrip style={{ marginBottom: S.md }} items={[{ label: 'Views · 7d', value: compact(week.totals.views) }, { label: 'New fans', value: `+${week.followers.new}` }, { label: 'Earned', value: `₹${num(Math.round(week.earnings?.net ?? 0))}`, money: true }]} />
      </Pressable> : null}</>,
    blinks: <><MyDayPin navigation={navigation} /><SparkRow navigation={navigation} /><GlowMoods navigation={navigation} /></>,
    tabs: <><TourSpot id="glow.tabs"><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}>{tabs.map(f => <Chip key={f} label={latestOn && f === 'Fresh' ? $t('app.screens.Social.latest_first', 'Latest first') : f} active={feed === f} onPress={() => setFeed(f)} />)}</View></TourSpot>
      {feed === 'For You' && isEleven(eleven) ? <FeedDial onChanged={() => fetchTab(0)} /> : null}
      {feed === 'Mood' ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm }} style={{ marginTop: S.sm }}>{moods.map(m => <Chip key={m.key} label={m.label} icon="smile" active={mood === m.key} onPress={() => setMood(m.key)} />)}</ScrollView> : null}
      {feed === 'Topics' ? <TopicsBar onChange={() => setTopicsRev(n => n + 1)} onError={m => show(m, 'err')} /> : null}
      {feed === 'Topics' && srv.key === key && !srv.loading && offerMore(srv.items.length, srv.next, autoTries.current) ? <Btn kind="ghost" title={$t("app.screens.Social.look_further_back", "Look further back")} icon="clock" onPress={() => fetchTab(srv.next)} style={{ marginTop: S.sm }} /> : null}
      {feed === 'Interests' ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm }} style={{ marginTop: S.sm }}>{['Food', 'Travel', 'Finance', 'Art', 'Sports'].map(m => <Chip key={m} label={m} icon="hash" active={interest === m} onPress={() => setInterest(m)} />)}</ScrollView> : null}</>,
    spark: <>{sparkOn && !plain ? <Pressable onPress={() => navigation.navigate('DailySpark')} accessibilityRole="button" accessibilityLabel={$t("app.screens.Social.open_daily_spark", "Open Daily Spark")}>
        <LinearGradient colors={skyHome?.glass ? [skyHome.glass.fill, skyHome.glass.fill] : [C.violetSoft, C.bg]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={[s.oneQ, skyHome?.glass ? { borderWidth: 1, borderColor: skyHome.glass.line } : null]}>
          {skyHome ? <View style={{ width: 44, height: 44, borderRadius: skyHome.radius.input, alignItems: 'center', justifyContent: 'center', backgroundColor: skyHome.c.accent }}><Icon name="spark" size={22} color={skyHome.c.onAccent} /></View> : <VibeMoji id={311} size={44} />}
          <View style={{ flex: 1 }}>{skyHome ? <Text style={[skyHome.type.small, { color: skyHome.c.inkSoft, fontFamily: skyHome.font.body }]}>{$t("app.screens.Social.daily_spark_plain", "Daily Spark ·")} {spark?.answered ? `${spark.total} answers` : 'Answer to see others'}</Text> : <Text style={T.tiny}>{$t("app.screens.Social.daily_spark", "DAILY SPARK ·")} {spark?.answered ? `${spark.total} ANSWERS` : 'ANSWER TO SEE OTHERS'}</Text>}<Text style={[T.h3, { marginTop: 2 }]}>{spark?.question ?? "What's a small habit that changed your year?"}</Text></View>
        </LinearGradient>
      </Pressable> : null}</>,
  };
  const picksOpen = feed === 'Circle'; const picksN = own && tabs.includes('Circle') ? newFromPicks(visible, st.following, since, Date.now()) : 0;
  const ownTop = own ? skyHere ? <LiveSkyCard where="home" title={`${greeting()}, ${(me?.name ?? 'there').split(' ')[0]}`} /> : <OwnHello hello={greeting()} name={(me?.name ?? 'there').split(' ')[0]} /> : null, catchMe = own && tabs.includes('Circle') ? <CatchMeUp n={picksN} open={picksOpen && tabs[0] !== 'Circle'} onPress={() => setFeed(picksOpen ? tabs[0] : 'Circle')} /> : null;
  const rest = <><Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} onPress={() => navigation.navigate('GlowExtras')} accessibilityRole="button" style={{ marginTop: S.sm, alignSelf: 'flex-start' }}><Text style={{ color: linkInk(), fontWeight: '700' }}><Lx s={$t("app.screens.Social.glow_extras_time_capsules_kudos", "Glowplus · time capsules, thanks →")} /></Text></Pressable>
      <OurApps /></>;
  // Release 22: stories, tabs, then posts. The greeting, shortcuts, numbers, Stream settings and Daily Spark follow the second post, so nothing is missing.
  const later = simple || isEleven(eleven) ? null : <View style={{ gap: S.sm, marginBottom: S.lg }}>{arranged.later.map(k => <React.Fragment key={k}>{k === 'hello' && own ? null : bits[k]}{k === 'stats' && feed === 'For You' ? <FeedDial onChanged={() => fetchTab(0)} /> : null}</React.Fragment>)}{arranged.later.includes('stats') || feed !== 'For You' ? null : <FeedDial onChanged={() => fetchTab(0)} />}{rest}</View>;
  /* owner fault 14 Dec: the bar is measured, so the Glow/Hush switch keeps its width at 320 and 360 (lib/topFit) */
  const searchBtn = skyHome ? 0 : 1; const need = msgBtn + searchBtn + menuN;
  const ours = !simpleShell && topFit(winW, 20, need + 1, 640).shown === need + 1;
  const lookTop = useFeature('lookCompact');
  const fit = topFit(winW, 20, need + (ours ? 1 : 0), 640);
  return (
    <View style={{ flex: 1 }}><Screen onEndReached={endReached} onScrollY={onScrollY} background={<HomeBg />} glassUnder onRefresh={online() ? () => fetchTab(null) : undefined}>
      <MindfulPause />
      <FestivalDay side="glow" />
      {simple ? null : <MotionArt slot="admin.festival_header" motionKey="admin.festival_header" kind="float" style={{ width: '100%', height: 64, marginBottom: 6 }} />}
      {/* v7 Glow home: one floating top card (Me · Glow⇄Hush · Search · Pings) — Hush is reached through the switch only */}
      <View style={[s.topCard, !ctl() && shadow, { gap: fit.gap, paddingHorizontal: fit.pad }, design() === 'tiles' && { marginRight: -64 }, ctl()?.bar, skyHome?.glass ? { backgroundColor: skyHome.glass.fill, borderColor: skyHome.glass.line, ...NO_SHADOW } : null]}>
        <Pressable onPress={() => navigation.navigate('Main', { screen: tabAlias('Profile') })} accessibilityRole="button" accessibilityLabel={$t("app.screens.Social.your_profile", "Your profile")}><Avatar name={me?.name ?? 'Me'} hue={me?.hue ?? 260} size={38} ring /></Pressable>
        <View style={{ flex: 1, minWidth: 0, alignItems: 'center' }}><DSwitch active="social" /></View>
        <TopBtnCap.Provider value={fit.size}>
        {ours ? (simpleShell ? null : <OurAppsTopButton />) : null}{/* Simple LoopVib: one header: me, the Glow/Hush switch, the bell */}
        {skyHome ? null : <SearchEntry navigation={navigation} from="home" />}
        {simpleShell && msgsOn ? <IconBtn name="chat" label={$t("app.screens.Social.messages", "Messages")} badge={glowMsgs ? msgUnread : both['chat']} onPress={() => glowMsgs ? navigation.navigate('GlowMessages') : switchModule(navigation, 'chat')} /> : null}{/* Simple LoopVib, owner 13 Dec: Glow's own door to messages, with the unread count, beside the bell */}
        <TopMenu navigation={navigation} unread={unread} IconBtn={IconBtn} max={lookTop ? 1 : fit.shown - msgBtn - searchBtn} />{/* owner 21 Dec, compact look: logo + two icons (search, menu with the alerts count) */}
        </TopBtnCap.Provider>
      </View>
      <ActingAsChip navigation={navigation} />{/* UX gap 9: which account this is (actingAsChip, OFF) */}
      <PromoSlot placement={Platform.OS === 'web' ? 'webapp' : 'header'} />
      {ownTop}<SideTiles navigation={navigation} />{simple ? <><OutboxBanner onPress={() => navigation.navigate('Outbox')} /><SparkRow navigation={navigation} />{catchMe}<HomePin navigation={navigation} /></> : <Mo motionKey="both.r72_shared_app_cold_start_stagger">{home ? <>{home.before.map(k => <React.Fragment key={k}>{bits[k]}</React.Fragment>)}<OutboxBanner onPress={() => navigation.navigate('Outbox')} />
      <PromoSlot placement="home_banner" /></>
        : <><OutboxBanner onPress={() => navigation.navigate('Outbox')} />
      <PromoSlot placement="home_banner" />{arranged.top.map(k => <React.Fragment key={k}>{k === 'tabs' ? catchMe : null}{bits[k]}</React.Fragment>)}</>}</Mo>}
      {simple ? null : <AddEmailCard navigation={navigation} />}
      {look.loops && !simple ? <LoopsFirst navigation={navigation} /> : null}
      <View style={{ height: S.lg }} />
      {showMosaic ? <Mosaic posts={mosaic.big} navigation={navigation} show={mediaUri} boxes={boxes} /> : null}
      {isEleven(eleven) && !simple ? <ElevenFeed key={key} d={eleven} mid={<View style={{ gap: S.lg, marginBottom: S.xl }}>{(Object.keys(bits) as HomePart[]).filter(k => !home!.before.includes(k)).map(k => <React.Fragment key={k}>{bits[k]}</React.Fragment>)}{rest}</View>} posts={list} navigation={navigation} cuAt={cuAt} catchUp={catchUpLine} boxes={boxes} play={!watch} full={p => <PostCard p={p} navigation={navigation} active={!watch} onWatch={openWatch} onHide={hideCard} />} promo={<PromoSlot placement="feed" />} ad={<SponsoredCard place="feed" />} /> : <>{tileFeed ? <TileGrid posts={rows} navigation={navigation} cuAt={cuAt} catchUp={catchUpLine} boxes={boxes} /> : rows.slice(0, cap).map((p, i) => <React.Fragment key={p.id}>{i === cuAt ? catchUpLine : null}<View onLayout={e => near.box(p.id, { y: e.nativeEvent.layout.y, h: e.nativeEvent.layout.height })}><FadeInUp index={i}><Placed near={near} id={p.id}><PostCard p={p} navigation={navigation} active={!watch} onWatch={openWatch} onHide={hideCard} /></Placed></FadeInUp></View>{i === 0 ? <PromoSlot placement="feed" /> : null}{i === 1 ? later : null}{i === 2 ? <SponsoredCard place="feed" /> : null}</React.Fragment>)}{tileFeed || rows.length < 2 ? later : null}</>}
      {waiting && !list.length ? <View><SkeletonCard /><SkeletonCard /></View>
        : !list.length && !srv.err && simple ? <Card style={{ alignItems: 'center', gap: S.md, padding: S.xl }}><Icon name="users" size={28} color={C.violet} /><Text style={[T.h3, { textAlign: 'center' }]}>{$t("app.screens.Social.simple_empty", "Posts from people you follow show here")}</Text><Btn title={$t("app.screens.Social.simple_find", "Find people")} icon="search" onPress={() => navigation.navigate('Main', { screen: 'Explore' })} /></Card>
        : !list.length && !srv.err ? <Text style={[T.small, { textAlign: 'center', marginTop: 30 }]}>{feed === 'Circle' ? 'Nothing here yet — follow creators to fill your Circle.' : `No posts in ${feed}${tag ? ` · ${tag}` : ''} yet.`}{feed === 'Circle' && online() ? <Text style={{ color: linkInk(), fontWeight: '700' }} accessibilityRole="button" onPress={() => navigation.navigate('Main', { screen: 'Explore' })}>{'\n\n'}{$t("app.screens.Social.find_people", "Find people to follow")}</Text> : null}</Text> : null}
      {srv.err && online() ? ((srv as any).closed ? <Text accessibilityRole="alert" style={[T.small, { textAlign: 'center', marginTop: S.sm }]}>{srv.err}</Text>      /* deep test 20 Dec: a closed section (e.g. 18 and older) said "retry" forever; now the server's reason */
        : <Btn small kind="ghost" title={$t('app.screens.Social.load_retry', "Couldn't load {feed}. Try again").replace('{feed}', feed)} icon="clock" onPress={() => fetchTab(null)} style={{ marginTop: S.sm }} />) : null}
      {live && asked && srv.next !== null ? (srv.loading ? <Text style={[T.small, { textAlign: 'center', marginVertical: S.lg }]}>{$t("app.screens.Social.loading_more", "Loading more…")}</Text> : <View style={{ height: 24 }} />)
        : !live && online() && more !== null ? <Btn small kind="ghost" title={more === -1 ? 'Loading…' : 'Load older posts'} icon="clock" disabled={more === -1} onPress={loadMore} style={{ marginTop: S.sm }} /> : null}
      {topicToast}
    </Screen>{watch && (nvOn || watch.video) ? <WatchFeed list="feed" posts={stream} start={watch} more={srv.key === key && srv.next != null} loading={srv.loading} failed={!!srv.err} loadMore={() => fetchTab(srv.next)} abs={x => mediaUri(x)!}
      who={p => ({ name: creator(p.by, p.authors).name, tag: (p as any).boosted ? (p as any).boostLabel ?? 'Boosted' : undefined })} onClose={closeWatch} onOpen={id => { closeWatch(); navigation.navigate('PostDetail', { id }); }} /> : null}</View>
  );
}

/** In a browser a page belongs to its place: a page that moves when the order changes takes the list along. What is on it still belongs to its Flick (the keys below). */
const pageKey = (p: any, i: number) => (Platform.OS === 'web' ? String(i) : p.id);
export function Motion({ navigation }: any) {
  const vlook = useVideoLook(); const loopV = useSwitch('loopLook'), wear = vlook ?? (loopV ? LOOP_VIDEO : null);   // LoopVib look (package step 69): only what the page wears. A look picked by staff or the person goes first, and what the page can do stays the same
  const vfont = useVideoFont();   // Videos fonts (videoFonts OFF = the phone's font)
    // owner 21 Dec: Videos looks A-D (videoLooks, OFF = today)
  const lookC = useFeature('lookCompact');      // 19 Dec compact look: small pill tabs on videos (lookCompact OFF = today)
  useLiveSync();
  const tr = useT();
  const { height, width, fontScale } = usePageWindow(); const ins = useSafeAreaInsets(); const partyOn = useFeature('watchParty'); const sideOn = [useFeature('videosSideVolume')].some(Boolean) && !vlook;/* the volume alone on the left */ const short = height < (sideOn && partyOn ? 900 : 760); const newLook = useFeature('videosLayout'); const rajiOn = useFeature('raji01'); const rajiMine = useRajiMine((newLook || sideOn) && rajiOn); const helpOn = (newLook || sideOn) && rajiOn && rajiMine;
  const word = useOwnWord(); const isOwnOn = useOwn(); const side = useOwnLook().videoSide !== false; const under = isOwnOn && !side;   /* round D: buttons on the glass side rail by default; words under only when the person picks it */   // our own places (ownNames, OFF): the buttons as words under the text, or at the side when the person chose that
  const simple = useSimple(); const [stopped, setStopped] = useState<string | null>(null); const [holding, setHolding] = useState(false);   // simple mode: tap = pause, double tap = like, hold = pause while held
  const tapAt = useRef(0); const tapT = useRef<ReturnType<typeof setTimeout> | null>(null); useEffect(() => () => { if (tapT.current) clearTimeout(tapT.current); }, []);
  const st = useSocial(useShallow(x => ({ posts: x.posts, myReacts: x.myReacts, blocked: x.blocked, saved: x.saved, following: x.following, requested: x.requested, react: x.react, save: x.save, share: x.share, follow: x.follow })));   // only what this page shows: a new chat or story doesn't draw three videos again
  const isVid = (p: Post) => p.kind === 'motion' || (p as any).mediaKind === 'video';
  // pause the visible Flick while another screen (comments, profile, chat) is on top
  const [focused, setFocused] = useState(true);
  useEffect(() => { const a = navigation?.addListener?.('focus', () => setFocused(true)); const b = navigation?.addListener?.('blur', () => setFocused(false)); return () => { a?.(); b?.(); }; }, [navigation]);
  // Flicks from the ranked server feed (/feed/v2?kind=video), paged as you swipe; the cached posts are the offline fallback. One list for each tab (lib/flickTabs).
  const [tabs, setTabs] = useState<Tabs<Post>>({});
  // EM-13-092: For you / Trending / Following / Fresh — the same ranked feed modes as the Stream, Flicks only
  const [fmode, setFmode] = useState<'foryou' | 'trending' | 'circle' | 'fresh' | 'friends'>('foryou'); const friendsOn = useConfig(c => (c.cfg.features as any).videosFriends === true); const fmodeRef = useRef(fmode); fmodeRef.current = fmode;
  const srv = tabOf(tabs, fmode); const asking = useRef(new Set<string>()); const listNow = useRef<{ list: any[]; phone: boolean; ad: boolean }>({ list: [], phone: false, ad: false });
  const load = (cursor: string | null = null) => {
    const k = fmodeRef.current, one = `${k}|${cursor ?? ''}`; if (!online() || asking.current.has(one)) return; asking.current.add(one); setTabs(t => asked(t, k));
    apiCall<any>('GET', flicksPath(k, cursor))
      .then(r => { const here = fmodeRef.current === k, l = listNow.current;
        const keep: Post[] = here && !cursor && l.phone ? l.list.slice(0, at.current + 1).filter(x => !x.__ad && !x.__end) : [];      // the phone's own copy is on the screen: what the person has seen stays, the new ones come after it
        if (here) rememberBoosts('flicks', r.items.filter((p: any) => !keep.some(q => q.id === p.id)), !cursor);
        setTabs(t => came(t, k, r.items.filter(isVid), r.next ?? null, cursor, Date.now(), keep)); })
      .catch(() => { if (fmodeRef.current === k && !cursor) dropBoosts('flicks'); setTabs(t => broke(t, k)); })
      .finally(() => asking.current.delete(one));
  };
  // Pull: page 1 again. Keeps the current Flicks and says so when it fails (load() above swallows errors by design).
  const [pulling, setPulling] = useState(false); const [pullErr, setPullErr] = useState(false);
  const pull = async () => {
    if (!online()) return; const mode = fmodeRef.current; setPulling(true); setPullErr(false);
    try { const r = await apiCall<any>('GET', flicksPath(mode)); if (fmodeRef.current === mode) { rememberBoosts('flicks', r.items, true); empties.current = 0; } setTabs(t => left(came(t, mode, r.items.filter(isVid), r.next ?? null, null, Date.now()), mode, 0)); }
    catch { setPullErr(true); } finally { setPulling(false); }
  };
  useEffect(() => { empties.current = 0; if (srv.items.length) { rememberBoosts('flicks', srv.items as any, true); return; } dropBoosts('flicks'); load(); }, [fmode]);      // a tab left a moment ago is found as it was (openTab)
  const [slow, setSlow] = useState<string | null>(null); const net = useOutbox(x => x.online); const on = net && online(); const wasOff = useRef(false);
  const waiting = !srv.items.length && !srv.at && !srv.failed && on;      // the server hasn't answered yet
  useEffect(() => { if (!waiting) return; const h = setTimeout(() => setSlow(fmode), WAIT_MS); return () => { clearTimeout(h); setSlow(null); }; }, [fmode, waiting]);
  useEffect(() => { if (!net) { wasOff.current = true; return; } if (!wasOff.current) return; wasOff.current = false; if (!srv.items.length) load(); else if (srv.failed) load(srv.next); }, [net]);      // the line is back: it goes on by itself
  // a page with no videos (older server without the kind filter) → keep paging, a few pages at most
  const empties = useRef(0);
  useEffect(() => { if (!srv.loading && !srv.failed && srv.next && srv.items.length < 3 && empties.current < 4) { empties.current++; load(srv.next); } }, [srv.next, srv.loading]);
  // The phone's own copy: offline, when the server can't be reached or takes long. In Following and Friends only what belongs there.
  const phone = !srv.items.length && !srv.at && (!on || srv.failed || slow === fmode); const [gone, setGone] = useState<string[]>([]);
  const reels = useMemo(() => { const mine = new Map(st.posts.map(p => [p.id, p]));
    const all: Post[] = srv.items.length ? srv.items.map(p => { const own = mine.get(p.id); return own ? { ...p, ...own } : p; }) : phone ? st.posts.filter(p => isVid(p) && (fmode === 'circle' ? st.following.includes(p.by) : fmode === 'friends' ? !!(p as any).friendsLiked?.length : true)) : [];
    return all.filter(p => !st.blocked.includes(p.by) && !gone.includes(p.id)); }, [srv.items, st.posts, st.blocked, st.following, phone, fmode, gone]);
  const [burst, setBurst] = useState<string | null>(null); const bare = useFocus().hides('counts');
  const plus = useSwitch('clipFeedPlus'); const { clipSnap } = useEngineValues('clipFeedPlus'); const love = useRef<LoveRef>(null); const finger = useRef([0, 0]);      // OFF: the heart in the middle, as before
  const burstOn = (id: string) => { if (plus) return love.current?.love(finger.current[0], finger.current[1]); setBurst(id); setTimeout(() => setBurst(null), 700); };
  const tapReact = (p: Post) => { if (!canLike(p)) return; st.react(p.id, 'heart'); burstOn(p.id); };
  const flip = (p: Post) => setStopped(x => (x === p.id ? null : p.id));
  // owner 16 Dec (videosClean, videosTapPause: OFF): the buttons go while a video plays, one touch shows them, two taps pause. A screen reader keeps them.
  const pc = usePlayerCfg(); const own = videosFor(pc, usePlaying(x => x.prefs)); const [reader, setReader] = useState(false); const hides = own.clean && !reader; const touchOwn = hides || own.tapPause; const [bars, setBars] = useState(true);
  useEffect(() => {
    if (Platform.OS === 'web') { const key = () => setBars(true); window.addEventListener('keydown', key); return () => window.removeEventListener('keydown', key); }      // a browser can't tell about a screen reader (react-native-web always says yes): any key shows the buttons
    AccessibilityInfo.isScreenReaderEnabled().then(setReader).catch(() => {}); const sub = AccessibilityInfo.addEventListener('screenReaderChanged', setReader); return () => sub?.remove?.(); }, []);
  const tapVideo = (p: Post) => {
    if (touchOwn) { const n = Date.now(); if (tapT.current) clearTimeout(tapT.current);
      if (isDoubleTap(n, tapAt.current)) { tapAt.current = 0; if (own.tapPause) { flip(p); setBars(true); } else tapReact(p); return; }
      tapAt.current = n; tapT.current = setTimeout(() => stopped === p.id ? flip(p) : hides ? setBars(b => !b) : simple || reader ? flip(p) : undefined, DOUBLE_TAP_MS); return; }
    if (!simple) return tapReact(p); const n = Date.now();
    if (isDoubleTap(n, tapAt.current)) { tapAt.current = 0; if (tapT.current) clearTimeout(tapT.current); if (!canLike(p)) return; if (doubleTapReacts(st.myReacts[p.id])) st.react(p.id, 'heart'); burstOn(p.id); return; }
    tapAt.current = n; if (tapT.current) clearTimeout(tapT.current); tapT.current = setTimeout(() => flip(p), DOUBLE_TAP_MS); };
  const [swiped, setSwiped] = useState(false); const hint = useSwipeHint(swiped);   // R72 slice 3: flicksSwipeHint (OFF = no hint)
  const current = useRef<string | null>(null);
  const [activeId, setActiveId] = useState<string | null>(null);   // only the visible Flick plays (audio fix)
  const at = useRef(0);   // the page in view
  const [shopOpen, setShopOpen] = useState<string | null>(null); const still = !!stopped && stopped === activeId; const held = still || (!!shopOpen && shopOpen === activeId);      // the product list of this video is open: the buttons stay
  const clean = hides && !bars && !held;
  useEffect(() => { setBars(true); }, [activeId, hides]);
  useEffect(() => { if (!hides || !bars || held || !focused || !activeId || activeId === 'end') return; const h = setTimeout(() => setBars(false), own.ms); return () => clearTimeout(h); }, [hides, bars, held, focused, activeId, own.ms]);
  useEffect(() => { hideBars(clean && focused); return () => hideBars(false); }, [clean, focused]);
  const onView = useRef(({ viewableItems }: any) => {
    if (!viewableItems?.length && listNow.current.list.length) return;      // between two pages: the video goes on until the next one is there
    if (viewableItems?.[0]?.index != null) { at.current = viewableItems[0].index; if (at.current > 0) setSwiped(true); setStopped(null); }
    const it0 = viewableItems?.[0]?.item; const id = it0 && !it0.__ad && !it0.__end ? it0.id : null; setActiveId(it0?.id ?? null);  // sponsored pages are counted by the ad events, not as Flick views
    if (current.current && current.current !== id) viewEnd(current.current);
    if (id && id !== current.current) viewStart(id, 'flicks');
    current.current = id;
  }).current;
  useEffect(() => () => { if (current.current) viewEnd(current.current); flushViews(); }, []);
  // #74: one sponsored page after the 3rd Flick (Glow only — useAd returns nothing in Hush or when ads are off)
  const flickAd = useAd('flicks'); const [adGone, setAdGone] = useState(false);
  if (flickAd && reels.length >= 3) cameAfter(flickAd, reels[2].id);
  const at0 = useRef(false); if (flickAd && !adGone && reels.length >= AD_AFTER && at.current < AD_AFTER) at0.current = true;      // an ad that comes late never moves the video somebody is watching
  const withAdOn = !!flickAd && !adGone && at0.current && reels.length >= AD_AFTER;
  const withAd: any[] = useMemo(() => pagesOf<any, any>(reels, withAdOn ? { id: `ad-${flickAd!.campaignId ?? flickAd!.id}`, __ad: flickAd } : null), [reels, withAdOn, flickAd]);
  listNow.current = { list: withAd, phone, ad: withAdOn };
  // The list tells what is in view after a swipe only. Another Flick can take the same place without one: the server's Flicks arriving, another tab, a pull, an ad.
  const tabWas = useRef(fmode); const startAt = useRef(0); if (tabWas.current !== fmode) { tabWas.current = fmode; at.current = startAt.current = pageAt(pageOf(srv.page, withAdOn), withAd.length); }   // another tab starts at its first Flick, one left a moment ago at the Flick it was on
  const flickList = useMemo(() => withAd.filter((x: any) => !x.__ad && x.mediaKind === 'video' && x.mediaUrl && untouched(x.edit, lensOf(x))).map((x: any) => outside(mediaUri(x.mediaUrl)!, x.text, false, x.id)), [withAd]);      // up next in the app's player
  // hands-free (handsFreeVideos, OFF): at a video's end the next one comes by itself; a sponsored page waits 15 s, a page without a video 8 s. Over: the video in view stops.
  const barSpace = useBarSpace(); const pageH = useFeature('lookCompact') ? height - barSpace : height; // the clean look stops each page above the bar
  const hf = useHandsFree(); const stillHere = useReduceMotion(); const flicks = useRef<FlatList>(null); const ran = useRef(false);
  const goOn = (id: string) => { const i = withAd.findIndex(x => x.id === id); if (i >= 0 && i === at.current && focused && i + 1 < withAd.length) flicks.current?.scrollToIndex({ index: i + 1, animated: !stillHere }); };
  const goNow = useRef(goOn); goNow.current = goOn; const noClip = (() => { const x = withAd.find(y => y.id === activeId); return !x || x.__end ? 0 : x.__ad ? 15_000 : (x as any).mediaKind === 'video' && x.mediaUrl ? 0 : 8000; })();
  useEffect(() => { if (!hf.until || !noClip || !activeId || !focused) return; const t = setTimeout(() => goNow.current(activeId), noClip); return () => clearTimeout(t); }, [hf.until, noClip, activeId, focused]);
  useEffect(() => { if (hf.until) { ran.current = true; return; } if (ran.current) { ran.current = false; setStopped(activeId); } }, [hf.until]);
  const signsOn = useHandSigns();      // hand signs (handSigns, OFF): what a hand in front of the camera asks for
  const bySign = (a: HandAct) => { const i = at.current, p: any = withAd[i]; if (a === 'next' || a === 'back') { const to = i + (a === 'next' ? 1 : -1); if (to >= 0 && to < withAd.length) flicks.current?.scrollToIndex({ index: to, animated: !stillHere }); return; }
    if (!p || p.__ad || p.__end) return; if (a === 'pause') { if (p.mediaKind === 'video') flip(p); return; } if (canLike(p)) { if (doubleTapReacts(st.myReacts[p.id])) st.react(p.id, 'heart'); burstOn(p.id); } };
  const toTop = () => flicks.current?.scrollToOffset({ offset: 0, animated: !stillHere });
  useVideoKeys({ on: focused, list: flicks, n: withAd.length, at, still: !!stillHere, flip: () => { const p = withAd.find(x => x.id === activeId); if (p && !p.__ad && !p.__end) { flip(p); setBars(true); } } });      // a computer: one turn of the wheel or one key is one video
  const openTab = (k: typeof fmode) => { if (k === fmode) return toTop(); const now = Date.now(), video = videoAt(at.current, listNow.current.ad); setTabs(t => { const x = left(t, fmode, video); return stillGood(tabOf(x, k), now) ? x : cleared(x, k); }); setFmode(k); };
  useEffect(() => { const i = withAd.findIndex(x => x.id === activeId); if (i >= 0) for (const x of withAd.slice(i + 1, i + 4)) { const u = x.__ad || x.__end ? null : posterOf(x); if (u) Image.prefetch(u).catch(() => {}); } }, [activeId, withAd]);      // the covers of the next three are there before the swipe
  const hereId = withAd[pageAt(at.current, withAd.length)]?.id;
  useEffect(() => { const i = pageAt(at.current, withAd.length), x = withAd[i]; at.current = i; onView({ viewableItems: x ? [{ item: x, index: i }] : [] }); }, [hereId]);
  const searchOn = useFeature('unifiedSearch');      // its button stands at the right end of the tabs
  // The title and the tabs. They are also there while videos load, when a tab is empty and after the last video: from an empty tab there was no way back to the others.
  const head = <View pointerEvents="box-none" onLayout={e => { const h = Math.round(e.nativeEvent.layout.height); setHeadH(x => (x === h ? x : h)); }} style={[s.reelTop, { top: ins.top + 10 }]}><Text style={[s.reelTitle, width < 400 && { fontSize: vfs(19) }]}>{isOwnOn ? word('watch', 'Videos') : simple ? $t("app.screens.Social.videos", "Videos") : tr('nav.Motion', 'Flicks')}</Text><View style={{ flex: 1 }} />
              {simple ? null : <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ width: searchOn ? width - 32 - 52 : '100%', flexGrow: 0, marginTop: S.xs }} contentContainerStyle={{ paddingRight: S.lg }}>{/* round D: the tabs sit on their own row under the title, so none is cut ("Frien") or under the side rail */}{([['foryou', $t('app.screens.extras.B15.for_you', 'For you')], ['trending', $t('app.screens.Social.trending', 'Trending')], ['circle', isOwnOn ? word('picks', 'Following') : $t('app.screens.extras.B12.following', 'Following')], ['fresh', $t('app.screens.extras.B11.fresh', 'Fresh')], ...(friendsOn ? [['friends', $t("app.screens.Social.friends", "Friends")]] : [])] as [typeof fmode, string][]).map(([k, l]) => <Pressable key={k} onPress={() => openTab(k)} accessibilityRole="tab" accessibilityState={{ selected: fmode === k }} hitSlop={6} style={{ paddingHorizontal: width < 400 ? 6 : S.sm, paddingVertical: S.xs, ...(lookC ? { minHeight: 32, justifyContent: 'center', borderRadius: R.pill, marginRight: S.xs, backgroundColor: fmode === k ? 'rgba(255,255,255,0.22)' : 'transparent' } : {}) }}>{/* 19 Dec compact look: small pill tabs */}
                <Text style={{ color: fmode === k ? '#fff' : 'rgba(255,255,255,0.6)', fontWeight: fmode === k ? '800' : '600', fontSize: vfs(13) }}>{l}</Text></Pressable>)}</ScrollView>}</View>;
  const [headH, setHeadH] = useState(0); const soundTop = Math.max(58, headH + 14);      // the small buttons begin under the tabs, also with large letters
  // 26 Dec: they stand in one column at the left, each on its own line (they lay on each other), and the speaker is always the last button of the side column, where a thumb is
  const rowOn = useConfig(c => { const f = c.cfg.features as any; return f.flicksSpeedChip === true || (!vlook && (f.flickFit === true || f.hlsRenditions === true)); });
  const handsTop = ins.top + soundTop, signsTop = handsTop, rowTop = signsTop + (signsOn ? 52 : 0), playTop = rowTop + (rowOn ? 44 : 0), smallTop = rowTop + (rowOn ? 44 : 0) + (pc?.everywhere ? 44 : 0), leftEnd = smallTop + (own.clean && pc?.everywhere ? 44 : 0);
  const railBottom = (newLook ? 204 : 188) - (pageH === height ? 0 : barSpace), infoBottom = pageH === height ? Math.max(120, barSpace + 20) : Math.max(20, 168 - barSpace);      // a page that ends above the tab bar: counted from there
  const tall = pageH - ins.top - ins.bottom, textLines = REEL_MIN ? 2 : tall < 600 ? 1 : tall < 700 ? 2 : 4;      // on a short phone the text leaves room for the buttons above it
  const moreOn = useFeature('flicksMoreSheet'); const [infoAt, setInfoAt] = useState<Record<string, number>>({}); const volBar = useFeature('videoControls');
  const pageWas = useRef(pageH); useEffect(() => { if (pageWas.current === pageH) return; pageWas.current = pageH; flicks.current?.scrollToOffset({ offset: at.current * pageH, animated: false }); }, [pageH]);      // the window has another size (a browser, a tablet turned): the same video stays, not two halves
  const openAuthor = (p: Post) => { if (p.by !== 'me' && !p.mine) return navigation.navigate('CreatorProfile', { id: p.by }); const names: string[] = navigation.getState?.()?.routeNames ?? []; const a = tabAlias('Profile'); navigation.navigate('Main', { screen: names.length && !names.includes(a) ? 'Profile' : a }); };      // my own: the Me tab, as on a post
  const sheet = useWatchSheet();
  return (
    <View style={{ flex: 1, backgroundColor: wear?.ground ?? '#000' }} onTouchStart={plus ? e => { finger.current = [e.nativeEvent.pageX, e.nativeEvent.pageY]; } : undefined}><SwipeCare at={activeId} navigation={navigation} />
      <TourSpot id="videos.watch" style={{ flex: 1 }}><FlatList key={fmode} style={pageH === height ? undefined : { flexGrow: 0, height: pageH }} data={withAd} keyExtractor={pageKey} ref={flicks} refreshing={pulling} onRefresh={pull} progressViewOffset={60} initialNumToRender={2} maxToRenderPerBatch={2} windowSize={3} pagingEnabled showsVerticalScrollIndicator={false} snapToInterval={pageH} decelerationRate={plus ? snapRate(clipSnap) : 'fast'}
        onViewableItemsChanged={onView} viewabilityConfig={{ itemVisiblePercentThreshold: 60 }} initialScrollIndex={startAt.current}
        getItemLayout={(_: any, index: number) => ({ length: pageH, offset: pageH * index, index })}   // every page is one screen high; a browser reports them all at 0, so the next Flick never started
        onEndReached={() => { if (srv.next && !srv.loading && !srv.failed) load(srv.next); }} onEndReachedThreshold={3}
        ListEmptyComponent={<View style={{ height: pageH }}>
          {on && !srv.failed && (srv.loading || !srv.at) ? <><FlickShape /><View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}><Ev motionKey="glow.loading_flick" kind="pop" when={srv.loading}><Text accessibilityLiveRegion="polite" style={{ color: '#fff', fontWeight: '700', textAlign: 'center' }}>{$t("app.screens.Social.loading_videos", "Loading videos…")}</Text></Ev></View></>
            : <FlickNone tab={fmode} state={!on ? 'offline' : srv.failed ? 'failed' : 'none'} onAgain={() => load()} onForYou={() => openTab('foryou')} onMake={() => navigation.navigate('NewPost', { mode: 'post' })} />}
          {head}</View>}
        renderItem={({ item: p0 }: { item: any }) => { if (p0.__ad) return <SponsoredPage key={p0.id} ad={p0.__ad} place="flicks" active={activeId === p0.id} height={height} onHide={() => setAdGone(true)} />; if (p0.__end) return <FlickEnd key="end" h={pageH} head={head} state={endOf(srv, on)} onAgain={() => load(srv.next)} onTop={toTop} onForYou={fmode === 'foryou' ? undefined : () => openTab('foryou')} />; const p = p0 as Post; const c = creator(p.by, p.authors); const mine = st.myReacts[p.id];
          const btns: any[] = [...(canLike(p) ? [{ i: mine ? null : 'heart', moji: mine ? reactionMoji(mine) : null, n: bare ? '' : reactionText(p, compact), on: () => st.react(p.id, 'heart'), l: 'React', a: $t('app.screens.Social.react', 'React') }] : []),
                { i: 'comment', n: bare ? '' : p.comments.length ? String(p.comments.length) : $t('app.screens.Social.comment_word', 'Comment'), on: () => online() && navigation.navigate('Comments', { id: p.id }), l: 'Comments', a: $t('app.screens.Social.comments', 'Comments') }, { i: 'send', n: bare ? '' : p.shares ? String(p.shares) : $t('app.screens.Social.share_word', 'Share'), on: () => { if (simple && online() && hushShown()) return navigation.navigate('ShareToChat', { type: 'post', id: p.id, title: p.text, from: 'glow' }); st.share(p.id); shareOutside(p); }, l: 'Share', a: $t('app.screens.Social.share', 'Share') },
                { i: 'bookmark', n: st.saved.includes(p.id) ? $t('app.screens.PostMedia.tracks_saved', 'Saved') : $t('app.screens.PostMedia.tracks_save', 'Save'), on: () => st.save(p.id), l: 'Save', a: st.saved.includes(p.id) ? $t('app.screens.PostMedia.tracks_saved', 'Saved') : $t('app.screens.PostMedia.tracks_save', 'Save') },
                ...(!REEL_MIN && !simple && online() && hushShown() ? [{ i: 'chat', n: $t('app.screens.Social.talk', 'Talk'), on: () => navigation.navigate('ShareToChat', { type: 'post', id: p.id, title: p.text }), l: 'Reel2Talk', a: $t('app.components.WatchButtons.talk', 'Send in a chat') }] : []),
                ...(!REEL_MIN && !simple && online() && hushShown() && partyOn && (p as any).mediaKind === 'video' ? [{ i: 'users', n: $t('app.screens.Social.party', 'Party'), on: () => navigation.navigate('ShareToChat', { type: 'post', id: p.id, title: p.text, party: true }), l: 'Watch together', a: $t('app.screens.Social.watch_together', 'Watch together') }] : [])];
          // 26 Dec: on a short phone the last buttons move into More instead of climbing over the search and the tabs
          const isVid = (p as any).mediaKind === 'video', moved: any[] = []; let hearIn = !vlook && isVid && !!sheet.open && !moreOn;      /* the sound's own page is in More: fewer buttons on the picture */
          if (moreOn && !under) { const most = railMost(pageH - (ins.top + 112) - railBottom) - 1 - (!sideOn && isVid ? 1 : 0);
            if (hearIn && btns.length + 1 > most) hearIn = false;
            for (const l of ['Watch together', 'Reel2Talk', 'Save']) { const i = btns.findIndex(b => b.l === l); if (i >= 0 && btns.length > Math.max(3, most)) moved.push(btns.splice(i, 1)[0]); } }
          const more = <FlickMore post={p} navigation={navigation} moved={moved} onSound={vlook || !hearIn ? sheet.open : undefined} onHidden={id => { setGone(x => [...x, id]); setTabs(t => without(t, id)); }} />;
          // owner 20 Dec: the rail never climbs into the header or the status bar (railFit measures what is really drawn)
          const shown = btns.filter(b => b.n).length + (!sideOn && isVid ? 1 : 0) + (hearIn ? 1 : 0);
          const fit = railFit({ n: btns.length + 1 + (!sideOn && isVid ? 1 : 0) + (hearIn ? 1 : 0), words: shown, numbers: btns.filter(b => /^\d/.test(b.n)).length, room: pageH - (ins.top + 112) - railBottom, btn: vlook ? 48 : 50, gap: wear ? Number(wear.rail.gap) : newLook ? 22 : 18, pad: vlook?.key === 'B' ? 24 : 0, fontScale, short }); const tight = fit !== 'full';
          const sound = hearIn ? <WatchSound style={[s.railBtn, tight && s.railBtnS]} label={tight ? undefined : $t('app.screens.Social.sound_word', 'Sound')} /> : null;
          const speaker = !sideOn && isVid ? <RailSpeaker style={[s.railBtn, wear && wear.btn, tight && s.railBtnS]} size={tight ? 22 : wear ? wear.icon : 26} word={tight ? undefined : [{ color: '#fff', fontWeight: '700', fontSize: vfs(12), textShadowColor: 'rgba(0,0,0,0.7)', textShadowRadius: 4 }, wear && wear.count, vfont ? { fontFamily: vfont } : null]} /> : null;
          // the volume alone at the left (videosSideVolume) ends above the name and the text; without room for its bar only the speaker stands there
          const free = (infoAt[p.id] ?? height) - 12, sideBar = !volBar || free - 172 >= leftEnd, sideAt = sideOn ? Math.max(leftEnd, Math.min(Math.round(height * 0.36), free - (volBar && sideBar ? 172 : 52))) : undefined;
          return (
          <Pressable key={p.id} {...HOLDS} accessibilityRole="button" accessibilityLabel={`${$t('app.screens.Social.a11y_video', 'Video')}${p.text ? ': ' + String(p.text).slice(0, 80) : ''}`} accessibilityHint={$t('app.screens.Social.a11y_video_hint', 'Tap to pause or play')} onPress={() => tapVideo(p)} onLongPress={simple ? () => setHolding(true) : undefined} onPressOut={simple ? () => setHolding(false) : undefined} delayLongPress={250} style={{ width: '100%', height: pageH }}>
            {(p as any).mediaKind === 'video' && p.mediaUrl ? <View style={StyleSheet.absoluteFill}><VideoClip key={hf.until ? `${p.mediaUrl}|on` : p.mediaUrl} onEnd={hf.until ? () => goOn(p.id) : undefined} onError={() => newVideo(p)} uri={mediaUri(p.mediaUrl)!} poster={posterOf(p)} keepPlace edit={(p as any).edit} lens={lensOf(p)} h={height} sound ownSpeaker={false} bleed={!!vlook} ctlTop={rowTop} sideTop={sideAt} sideBar={sideBar} player={{ title: (p as any).text, post: p.id, list: flickList, style: { top: playTop, left: 16 } }} active={activeId === p.id && focused} flick={{ onTap: () => tapVideo(p), paused: simple ? holding || stopped === p.id : touchOwn && stopped === p.id, plain: simple || touchOwn, clean }} /></View> : <Thumb hue={p.hue} w="100%" h={height} radius={0} />}
            <View pointerEvents={clean ? 'none' : 'box-none'} accessibilityElementsHidden={clean} importantForAccessibility={clean ? 'no-hide-descendants' : 'auto'} style={[StyleSheet.absoluteFill, clean && { opacity: 0 }]}>
            <LinearGradient pointerEvents="none" colors={['rgba(0,0,0,0.35)', 'transparent', 'transparent', 'rgba(0,0,0,0.7)']} style={StyleSheet.absoluteFill} />
            {under ? <LinearGradient pointerEvents="none" colors={['transparent', 'rgba(0,0,0,0.6)']} style={{ position: 'absolute', left: 0, right: 0, bottom: 0, height: '50%' }} /> : null}
            {touchOwn && still && activeId === p.id ? <View pointerEvents="none" style={[StyleSheet.absoluteFill, { alignItems: 'center', justifyContent: 'center' }]}><View style={s.bigPlay}><Icon name="play" size={40} color="#fff" /></View></View> : null}
            {own.clean && pc?.everywhere && (p as any).mediaKind === 'video' && p.mediaUrl && untouched((p as any).edit, lensOf(p)) ? <Pressable hitSlop={{ top: 4, bottom: 4, left: 12, right: 12 }} accessibilityRole="button" onPress={() => { play(outside(mediaUri(p.mediaUrl)!, p.text, false, p.id), flickList, { small: true }); navigation.navigate(tabAlias('Home')); }} style={[s.smallBtn, { top: smallTop }]}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(13) }}>{$t('app.screens.Social.make_small', 'Make it small')}</Text></Pressable> : null}
            {burst === p.id ? <View style={s.burst}><VibeMoji id={7} size={120} /></View> : null}
            {head}
            {under ? null : <LinearGradient pointerEvents="none" colors={['transparent', 'rgba(0,0,0,0.32)']} start={{ x: 0, y: 0 }} end={{ x: 1, y: 0 }} style={{ position: 'absolute', right: 0, width: 92, top: '28%', bottom: 0 }} />}{/* bare icons stay readable on a bright video */}
            {under ? null : <View style={[s.rail, { bottom: railBottom }, tight && { gap: fit === 'dense' ? DENSE_GAP : TIGHT_GAP }, newLook && !tight && { gap: 22 }, wear && !tight && wear.rail]}>{/* videosLayout: evenly spaced, clear of the tabs and the place card */}
              {btns.map((b: any) => (<TourSpot key={b.l} id={b.l === 'Share' ? 'videos.share' : 'videos.' + b.l}>
                <Pressable accessibilityRole="button" key={b.l} onPress={b.on} accessibilityLabel={b.a ?? b.l} style={{ alignItems: 'center', gap: S.xs }}>
                  <Ev motionKey="glow.like_on_flick" kind="pop" when={b.l === 'React' && !!mine} trigger={mine}><View style={[s.railBtn, wear && wear.btn, tight && s.railBtnS]}>{b.moji ? <VibeMoji id={b.moji} size={tight ? 26 : 30} /> : <Ev motionKey="glow.pause" kind="pop" when={b.i === 'play' || b.i === 'pause'} trigger={b.i}><Icon name={b.i} size={tight ? 22 : wear ? wear.icon : 26} color="#fff" /></Ev>}</View></Ev>
                  {b.n && (!tight || (fit === 'tight' && /^\d/.test(b.n))) ? <Text style={[{ color: '#fff', fontWeight: '700', fontSize: vfs(12), textShadowColor: 'rgba(0,0,0,0.7)', textShadowRadius: 4 }, wear && wear.count, vfont ? { fontFamily: vfont } : null]}>{b.n}</Text> : null}
                </Pressable></TourSpot>))}
              {sound}
              {more}
              {speaker}
            </View>}
            {helpOn && !simple ? <Pressable accessibilityRole="button" onPress={() => navigation.navigate('RajiAsk')} hitSlop={8} accessibilityLabel={$t('app.screens.Social.raji_help', 'RAJI help')} style={{ position: 'absolute', right: 16, top: ins.top + 10, flexDirection: 'row', alignItems: 'center', gap: 6, backgroundColor: 'rgba(0,0,0,0.45)', borderRadius: R.pill, paddingHorizontal: S.md, minHeight: 36 }}><Icon name="spark" size={14} color="#fff" /><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(12) }}>{$t('app.screens.Social.raji_help', 'RAJI help')}</Text></Pressable> : null}
            <View onLayout={sideOn ? e => { const y = Math.round(e.nativeEvent.layout.y); setInfoAt(x => (x[p.id] === y ? x : { ...x, [p.id]: y })); } : undefined} style={[s.reelInfo, { bottom: infoBottom }, under && { right: 18, bottom: 96 + ins.bottom }, wear && !under && wear.info]}>{/* vl5: clear of the tab bar on tall phones */}
              <AnsweringTag post={p} dark /><PathChoices post={p} dark /><DrawCard post={p} dark /><MadeGameCard post={p} dark />
              {fmode === 'friends' && (p as any).friendsLiked?.length ? <Text numberOfLines={1} style={{ color: '#fff', fontWeight: '700', marginBottom: S.xs }}>{$t("app.screens.Social.liked_by", "Liked by {names}").replace('{names}', (p as any).friendsLiked.join(', '))}</Text> : null}
              <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
                {/* owner 27 Dec: the face and the name open the profile */}
                <Pressable onPress={() => openAuthor(p)} hitSlop={{ top: 6, bottom: 6, left: 8 }} accessibilityRole="button" accessibilityLabel={$t('app.screens.Social.open_profile', 'Open the profile of {name}').replace('{name}', c.name)} style={{ flexShrink: 1, minHeight: 44, flexDirection: 'row', alignItems: 'center', gap: 10 }}><Avatar name={c.name} hue={c.hue} size={38} ring />
                <Mo motionKey="glow.r72_flicks_video_creator_name_marquee" style={{ flexShrink: 1 }}><Text style={[{ color: '#fff', fontWeight: '700', flexShrink: 1, textShadowColor: 'rgba(0,0,0,0.6)', textShadowRadius: 4 }, wear && wear.handle, vfont ? { fontFamily: vfont } : null]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{c.handle}</Text></Mo></Pressable>
                {p.mine || p.by === 'me' ? null : <Ev motionKey="glow.follow_from_flick" kind="pop" trigger={followLabel(st, p.by)}><Pressable accessibilityRole="button" onPress={() => st.follow(p.by)} hitSlop={6} style={[s.followBtn, wear && wear.follow]}><Text style={[{ color: '#fff', fontWeight: '700', fontSize: vfs(12) }, wear && wear.followText, vfont ? { fontFamily: vfont } : null]}>{followLabel(st, p.by)}</Text></Pressable></Ev>}
              </View>
              {(p.text ?? '').trim() ? <Ev motionKey="glow.swipe_next" kind="pop" when={activeId === p.id} trigger={activeId}><Text style={[{ color: '#fff', fontWeight: '600', marginTop: 6, fontSize: vfs(15), lineHeight: 22 }, tall < 700 ? null : wear?.text]} numberOfLines={textLines}><MojiInline s={p.text ?? ''} size={18} /></Text></Ev> : null}
              {(p as any).sponsored ? <Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(12), marginTop: S.xs }}>{(p as any).sponsoredBy ? $t('app.hoodSponsor.by', 'Sponsored by {name}').replace('{name}', (p as any).sponsoredBy) : $t('app.campaign.sponsored', 'Sponsored')}</Text> : null}
              {p.aiMade ? <Text style={{ color: 'rgba(255,255,255,0.85)', fontSize: vfs(12), marginTop: S.xs }}>{$t("app.screens.Social.ai_made", "Made with AI")}</Text> : null}
              {(p as any).edit?.next ? <WhatNext key={p.id} id={p.id} navigation={navigation} flick /> : null}{(p as any).edit?.duetSync ? <DuetScore edit={(p as any).edit} /> : null}
              <Ev motionKey="glow.sound_tag" kind="pop" when={activeId === p.id} trigger={activeId}><View style={{ flexDirection: 'row', alignItems: 'center', gap: 6, marginTop: S.sm }}><FlickSound postId={p.id} has={!!p.sound} navigation={navigation}><Icon name="music" size={14} color="#fff" /><Text numberOfLines={1} style={{ flexShrink: 1, color: 'rgba(255,255,255,0.8)', fontWeight: '600', fontSize: vfs(12) }}>{$t("app.screens.Social.original_audio", "Original audio ·")} {c.name}</Text></FlickSound></View></Ev>
              <PlaceStrip p={p} navigation={navigation} light />
              {activeId === p.id ? <DishOnPost postId={p.id} has={!!(p as any).canvas?.dish} dark /> : null}
              <ProductTags postId={p.id} count={((p as any).canvas?.products ?? []).length} navigation={navigation} dark onOpen={o => setShopOpen(o ? p.id : null)} by={{ id: p.by, name: c.name, mine: p.by === 'me' || !!p.mine }} />
              {activeId === p.id ? <OnPost post={p} mine={p.by === 'me' || !!p.mine} navigation={navigation} dark /> : null}
              {under ? <WatchButtons p={p} list={btns} saved={st.saved.includes(p.id)} active={activeId === p.id} navigation={navigation}>{sound}{more}{isVid && !sideOn ? <RailSpeaker size={20} style={[s.railBtn, s.railBtnS]} /> : null}</WatchButtons> : null}
            </View>
            </View>
            {clean && speaker ? <View style={[s.rail, { bottom: railBottom }, wear && !tight && wear.rail, { backgroundColor: 'transparent', borderColor: 'transparent' }]}>{speaker}</View> : null}{/* owner 21 Dec: the speaker stays in the clean picture, on the same spot */}
          </Pressable>); }} /></TourSpot>
      {pullErr ? <Text accessibilityRole="alert" style={{ position: 'absolute', top: ins.top + 80, alignSelf: 'center', color: readable(C.danger), backgroundColor: C.danger, borderRadius: 12, overflow: 'hidden', paddingHorizontal: S.md, paddingVertical: vsp(5), fontWeight: '700' }}>{$t("app.screens.Social.couldn_t_refresh_pull_to_try_again", "Couldn’t refresh. Pull to try again.")}</Text> : null}
      <OfflinePill style={{ position: 'absolute', top: ins.top + 50, left: 20 }} />
      {simple || clean ? null : <View style={{ position: 'absolute', top: ins.top + 50, right: 16 }}><SearchEntry navigation={navigation} from="flicks" dark /></View>}
      <LightStatusBar />
      {clean ? null : <HandsFreeChip hf={hf} top={ins.top + 6} right={helpOn && !simple ? 132 : 12} />}
      {simple && !clean ? withAd.filter(p => p.id === activeId && p.mediaKind === 'video' && p.mediaUrl).map(p => { const b = { i: stopped === p.id ? 'play' : 'pause' } as const; return <Pressable key={p.id} onPress={() => flip(p)} accessibilityRole="button" accessibilityLabel={stopped === p.id ? $t("app.screens.Social.play", "Play") : $t("app.screens.Social.pause", "Pause")} style={[s.topBtn, { top: ins.top + 6, right: hf.offered ? 64 : 12 }, !!hf.until && { right: 108 }]}><Icon name={b.i} size={20} color="#fff" /></Pressable>; }) : null}
      {signsOn && focused ? <HandSigns top={signsTop} onAct={bySign} /> : null}
      {hint && !clean && reels.length > 1 ? <SwipeHint /> : null}
      {sheet.panel}
      {plus ? <LoveBurst ref={love} /> : null}
      {plus && !hf.until && activeId && !withAd.find(x => x.id === activeId)?.__ad ? <NextLine id={activeId} hold={!focused || held || holding} bottom={height - pageH} onNext={id => goNow.current(id)} /> : null}
    </View>
  );
}

export const Sparks = withParams((p: any) => <BlinkAt key={p.route?.params?.id ?? ''} {...p} />, [], 'Blink', (p: any) => !!p.route?.params?.id || useSocial.getState().sparks.length > 0);
/** Opened from a notification with a Blink's id: that one, also when the phone's list is older than it. */
function BlinkAt(p: any) {
  const id: string | undefined = p.route?.params?.id; const find = () => useSocial.getState().sparks.findIndex(x => x.id === id);
  const [start, setStart] = useState<number | null>(() => { const n = find(); return !id ? Number(p.route?.params?.start ?? 0) : n >= 0 ? n : null; }); const [gone, setGone] = useState(false);
  useEffect(() => { if (start !== null) return; let live = true; refresh().catch(() => {}).finally(() => { if (!live) return; const n = find(); n >= 0 ? setStart(n) : setGone(true); }); return () => { live = false; }; }, []);
  if (gone && !online()) return <Screen><Header title={$t("app.screens.Social.story", "Story")} /><LoadState offline loading={false} err={null} onRetry={() => {}} empty={null} /></Screen>;
  if (gone) return <MissingParam navigation={p.navigation} what="Story" />;
  return start === null ? <View style={{ flex: 1, backgroundColor: '#000', justifyContent: 'center' }}><ActivityIndicator color="#fff" /></View> : <SparksScreen {...p} start={start} />;
}
function SparksScreen({ navigation, start }: any) {
  const placeOn = useConfig(x => (x.cfg.features as any).placeBlinks === true);   // L1327 (OFF): the Blink's place opens the Blinks from there
  const boostOpen = useConfig(x => screenSectionOn('BoostCreate', x.cfg.features as any));      // boosting closed: no "Boost" on one's own Story
  const st = useSocial(); const ins = useSafeAreaInsets(); const simple = useSimple(); const pull = usePullDown(simple, () => navigation.goBack());   // swipe down closes; the Close button stays
  const [paused, setPaused] = useState(false);   // simple mode: the visible Pause button; holding still pauses too
  const reacting = useRef(false);
  /** A reaction goes to the author as a reply to the Story, with our emoji in it. "Sent" is said only after the server took it. */
  const reactTo = async (sid: string, by: string, id: number) => {
    if (reacting.current || sent) return; reacting.current = true; setHeld(true);
    try { await mayGoPlain(dmWith(useChat.getState().convs, by), 'share'); await apiCall('POST', `/sparks/${sid}/reply`, { text: mojiToText('vibe', id, VIBEMOJI[id - 1]?.category), ...(simple ? { module: 'glow' } : {}) }); if (openId.current === sid) setSent(id); }
    catch (e: any) { flash(e?.message || $t('app.screens.Social.reaction_not_sent', "Your reaction wasn't sent. Try again."), 'err'); } finally { reacting.current = false; setHeld(false); }
  };
  const viewersOn = useFeature('storyViewers');   // the reply box comes with it
  const repostOn = useSwitch('blinkReposts');   // R187 s21: a repost draws its original (agreed with vibeloop6); OFF = today exactly
  const [i, setI] = useState<number>(start); const [sent, setSent] = useState<number | null>(null); const [sentMsg, setSentMsg] = useState<string | null>(null); const [held, setHeld] = useState(false); const chainsOn = useFeature('blinkChains');
  const sp = st.sparks[i]; const openId = useRef(''); openId.current = sp?.id ?? ''; const c = sp ? creator(sp.by, (sp as any).authors) : null;
  // R187 s21: a repost Blink has no media of its own; with blinkReposts on and the server's `repost` card present it draws the ORIGINAL
  // (media, lens, place, layers) through the same calls; otherwise exactly today's Blink.
  const rp: any = sp && repostOn && !sp.mediaUrl ? (sp as any).repost : null;   // only the drawing fields: the Blink stays the reposter's (author, id, text)
  const [middle, setMiddle] = useState(0); const [rows, setRows] = useState(0); const wasTight = useRef('');   // the poll and stickers stay above the comments, Repost and reply rows
  const [opened, setOpened] = useState<{ id: string; mediaUrl: string } | null>(null); const closed = sp ? closedFor(sp, sp.by === 'me') : null; const looking = !!closed && opened?.id === sp!.id;   // a Story with a look limit (blinkLimits)
  useEffect(() => { if (!opened) return; const t = setTimeout(() => setOpened(null), (closed?.sec ?? 10) * 1000); return () => clearTimeout(t); }, [opened]); useEffect(() => setOpened(null), [i]);
  const shown: any = looking ? { ...sp, mediaUrl: opened!.mediaUrl } : rp ? { ...sp, mediaUrl: rp.mediaUrl, hue: rp.hue, lens: rp.lens, place: rp.place, layers: rp.layers } : sp;
  const turns = useSwitch('storyTurns'), livePoll = useSwitch('pollLive'); const turnOwn = useEngineValues('storyTurns'); const winW = usePageWindow().width;      // the social engines, 26 Dec (OFF): how a story turns, and a poll as one live bar
  const turned = (body: React.ReactElement) => (turns ? <StoryTurn at={i} who={String(sp?.by)} w={winW} secs={turnOwn.storySec} drift={!shown?.layers?.length && !isVideoUrl(shown?.mediaUrl) && !isAudioUrl(shown?.mediaUrl)}>{body}</StoryTurn> : body);
  const lenRef = useRef(0);
  useEffect(() => { if (!sp) return; lenRef.current = 0; st.seeSpark(sp.id); setSent(null); setPaused(false); }, [i]);
  const part = () => 0.1 / (turns && !isVideoUrl(st.sparks[i]?.mediaUrl ?? '') ? turnOwn.storySec : storySecs(isVideoUrl(st.sparks[i]?.mediaUrl ?? '') ? (lenRef.current || -1) : 0));   // owner 21 Dec: a video Story runs its whole length (up to 60 s), not 5 s; StoryLine keeps the time (hold anywhere to pause)
  // #74: one sponsored page after the 3rd Blink (Glow only), auto-continues after 6 s or on tap
  const blinkAd = useAd('blinks'); const [adOn, setAdOn] = useState(false); const adShown = useRef(false); const { height: winH } = useWindowDimensions();
  const advance = () => { if (blinkAd && !adShown.current && i === 2 && st.sparks.length > 3) { adShown.current = true; setAdOn(true); return; } if (i < st.sparks.length - 1) setI(i + 1); else navigation.goBack(); };
  const adMany = !!adPages(blinkAd as any, useSwitch('adStoryPages'));   // a story ad of several pages says itself when it is over
  useEffect(() => { if (!adOn || adMany) return; const t = setTimeout(() => { setAdOn(false); setI(x => x + 1); }, adStay(blinkAd)); return () => clearTimeout(t); }, [adOn, adMany]);
  useEffect(() => { if (!sp || adOn) return; rememberBoosts('blink', [sp as any], true); boostStart(sp.id, 'blink'); return () => boostEnd(sp.id); }, [sp?.id, adOn]);   // a boosted Blink counts when it is seen, not under the ad
  useBlinkShot(adOn ? undefined : sp?.id, sp?.by === 'me');
  const nothing = !sp || !c; const seen = useRef(false); if (!nothing) seen.current = true;
  useEffect(() => { if (!(nothing && !adOn && (seen.current || st.sparks.length))) return; const t = setTimeout(() => { if (useSocial.getState().sparks[i]) return; if (navigation.canGoBack()) navigation.goBack(); else navigation.navigate('Main'); }, 800); return () => clearTimeout(t); }, [nothing, adOn, st.sparks.length]);   /* vl2 21 Dec: re-check after 800 ms, so a list refresh at open never closes the viewer at once */   // the Blink ended or was removed while it was open: never a blank page. Not while the list is still loading
  if (adOn && blinkAd) return (
    <View style={{ flex: 1, backgroundColor: '#000' }}>
      <SponsoredPage ad={blinkAd} place="blinks" height={winH} onHide={() => { setAdOn(false); setI(x => x + 1); }} onDone={() => { setAdOn(false); setI(x => x + 1); }} />
      <Pressable hitSlop={{ top: 3, bottom: 3, left: 12, right: 12 }} onPress={() => { setAdOn(false); setI(x => x + 1); }} style={{ position: 'absolute', right: 16, bottom: 48, backgroundColor: 'rgba(255,255,255,.9)', borderRadius: 18, paddingHorizontal: S.lg, paddingVertical: vsp(10) }} accessibilityRole="button"><Text style={{ fontWeight: '700', color: INK_ON_LIGHT }}>{$t("app.screens.Social.continue", "Continue ›")}</Text></Pressable>
    </View>);
  if (!sp || !c) return null;
  const vote = st.votes[sp.id]; const rowsAt = ins.bottom + (simple ? 84 : 140);
  const room = storyRoom({ screen: winH, top: ins.top + (simple ? 120 : 68), bottom: rowsAt, middle, rows }), tight = room.tight || wasTight.current === sp.id; if (room.tight) wasTight.current = sp.id;   // once folded it stays folded for this Story: no jumping
  return (
    <View {...pull} style={{ flex: 1, backgroundColor: '#000' }}>
      {turned(<View style={StyleSheet.absoluteFill}>{isAudioUrl(shown.mediaUrl) ? <View style={{ flex: 1, backgroundColor: `hsl(${shown.hue}, 55%, 32%)`, alignItems: 'center', justifyContent: 'center', padding: vsp(30) }} accessibilityLabel={$t("app.screens.Social.voice_blink", "Voice Blink")}><Icon name="music" size={56} color="#fff" /><View style={{ width: '90%', marginTop: 20 }}><VoicePlayer uri={mediaUri(shown.mediaUrl)!} me /></View></View> : isVideoUrl(shown.mediaUrl) ? <VideoClip key={sp.id} uri={mediaUri(shown.mediaUrl)!} lens={lensOf(shown)} city={shown.place} h={2000} sound ownSpeaker={false} active={!held} onLength={d => { lenRef.current = d; }} /> : <Media uri={mediaUri(shown.mediaUrl)} hue={shown.hue} lens={lensOf(shown)} city={shown.place} h={winH} />}<CanvasText stickers={shown.layers} base={30} play={!held} /></View>)}
      <Pressable accessibilityRole="button" accessibilityLabel={$t("app.screens.Social.next_blink", "Next Blink")} accessibilityActions={[{ name: 'previous', label: $t("app.screens.Social.previous_blink", "Previous Blink") }]} onAccessibilityAction={() => setI(Math.max(0, i - 1))} style={StyleSheet.absoluteFill} onPressIn={() => setHeld(true)} onPressOut={() => setHeld(false)} onLongPress={() => {}} delayLongPress={250} onPress={e => { tapBack((e.nativeEvent as any).locationX) ? setI(Math.max(0, i - 1)) : advance(); }} />
      <LinearGradient pointerEvents="none" colors={['rgba(8,12,30,0.5)', 'rgba(8,12,30,0)']} style={{ position: 'absolute', top: 0, left: 0, right: 0, height: ins.top + 132 }} />{/* the top row stays readable on a light story */}
      <View style={{ position: 'absolute', top: ins.top + 8, left: 12, right: 12 }} pointerEvents="box-none">
        <Mo motionKey="glow.r72_blinks_stories_hold_to_pause_dim" trigger={held}><View style={{ flexDirection: 'row', gap: S.xs }}>{st.sparks.map((_, j) => <Ev key={j} motionKey="glow.progress_bars" kind="pop" when={j === i} trigger={i} style={s.progBg}>{j === i ? <StoryLine id={i} runs={!held && !paused && !closed} part={part} onEnd={advance} style={s.progFg} /> : j < i ? <View style={[s.progFg, { width: '100%' }]} /> : null}</Ev>)}</View></Mo>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, marginTop: S.md }}>
          <Avatar name={c.name} hue={c.hue} size={36} />
          <Text style={{ flexShrink: 1, color: '#fff', fontWeight: '700' }}>{c.name}</Text><Text style={{ color: 'rgba(255,255,255,0.7)', fontWeight: '600' }}>{ago(sp.at)}</Text>{placeOn && (sp as any).place ? <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} accessibilityRole="link" onPress={() => navigation.navigate('PlaceBlinks', { name: (sp as any).place })}><Text style={{ color: '#fff', fontWeight: '700', textDecorationLine: 'underline' }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{(sp as any).place}</Text></Pressable> : null}{(sp as any).boosted ? <BoostedTag label={(sp as any).boostLabel} /> : null}{boostOpen && sp.by === 'me' ? <Pressable onPress={() => navigation.navigate('BoostCreate', { targetKind: 'blink', targetId: sp.id, title: sp.text })} accessibilityRole="button" accessibilityLabel={$t("app.screens.Social.boost_this_blink", "Boost this Blink")} hitSlop={{ top: 14, bottom: 14, left: 4, right: 4 }}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(12), opacity: 0.9 }}>{$t("app.screens.Social.boost", "Boost")}</Text></Pressable> : null}
          {sp.close ? <Ev motionKey="glow.close_friends_tag" kind="stamp"><Tag label={$t("app.screens.Studio.close_friends", "Close friends")} color={C.ink} bg={noGreen('#2FB67C')} /></Ev> : null}
          {(sp as any).card?.of ? <Pressable onPress={() => navigation.navigate('PostDetail', { id: (sp as any).card.of })} hitSlop={{ top: 7, bottom: 7, left: 4, right: 4 }} style={s.chainPill} accessibilityRole="button"><Text style={{ fontWeight: '700', fontSize: vfs(12), color: C.ink }}>{$t("app.screens.Social.card_post", "See the post")}</Text></Pressable> : null}
          <View style={{ flex: 1 }} />{chainsOn && ((sp as any).chainId || (sp as any).chainOpen) && online() ? <Pressable hitSlop={{ top: 7, bottom: 7, left: 4, right: 4 }} onPress={() => navigation.navigate('BlinkChain', { id: (sp as any).chainId ?? sp.id })} style={s.chainPill} accessibilityRole="button" accessibilityLabel={$t("app.screens.Social.open_blink_chain", "Open Blink Chain")}><Icon name="link" size={14} color={onSpark(C.ink)} /><Text style={{ fontWeight: '700', fontSize: vfs(12), color: onSpark(C.ink) }}>{$t("app.screens.Social.chain", "Chain")}</Text></Pressable> : null}<IconBtn dark name="close" label={$t("app.screens.Social.close", "Close")} size={38} onPress={() => navigation.goBack()} />
        </View>
        {isVideoUrl(shown.mediaUrl) && untouched((shown as any).edit, lensOf(shown)) ? <View pointerEvents="box-none" style={{ flexDirection: 'row', justifyContent: 'flex-end', marginTop: S.sm + 52 }}><OpenInPlayer uri={mediaUri(shown.mediaUrl)!} hush before={() => navigation.goBack()} /></View> : null}{/* owner 20 Dec: its own line, never over Close or the sound button */}
      </View>
      {/* owner 21 Dec: no floating prev/pause/next row; tap the left side for back, the right side for next, hold to pause, as people expect */}
      <Pressable accessibilityRole="button" accessibilityLabel={$t("app.screens.Social.story_prev", "Previous story")} onPress={() => setI(Math.max(0, i - 1))} onPressIn={() => setHeld(true)} onPressOut={() => setHeld(false)} onLongPress={() => {}} style={{ position: 'absolute', left: 0, top: ins.top + 60, bottom: rowsAt, width: '30%' }} />
      {false ? <View pointerEvents="box-none" style={{ position: 'absolute', left: 12, right: 12, top: ins.top + 68, flexDirection: 'row', justifyContent: 'space-between' }}>
        {([['back', $t("app.screens.Social.story_prev", "Previous story"), () => setI(Math.max(0, i - 1)), i > 0], [paused ? 'play' : 'pause', paused ? $t("app.screens.Social.play", "Play") : $t("app.screens.Social.pause", "Pause"), () => setPaused(!paused), true], ['chevron', $t("app.screens.Social.story_next", "Next story"), advance, true]] as [any, string, () => void, boolean][]).map(([icon, label, go, show]) =>
          <Pressable key={label} disabled={!show} accessibilityRole="button" accessibilityLabel={label} accessibilityElementsHidden={!show} onPress={go} style={{ width: 44, height: 44, borderRadius: R.pill, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(0,0,0,0.28)', opacity: show ? 1 : 0 }}><Icon name={icon} size={20} color="#fff" /></Pressable>)}
      </View> : null}
      {isVideoUrl(shown.mediaUrl) ? <View pointerEvents="box-none" style={{ position: 'absolute', right: 9, top: ins.top + 64, flexDirection: 'row', gap: S.xs }}><WatchSound onOpen={setHeld} /><KeptSpeaker /></View> : null}{/* over the touch areas: the clip's own speaker lay under them and a tap went to the next story */}
      <View style={s.sparkCenter} pointerEvents="box-none"><View pointerEvents="box-none" onLayout={e => { const h = Math.round(e.nativeEvent.layout.height); setMiddle(h); }} style={{ alignItems: 'center', alignSelf: 'stretch' /* starts at STORY_START */, transform: [{ translateY: -room.up }] }}>
        <Ev motionKey="glow.open_blink" kind="pop"><Ev motionKey="glow.next_blink" kind="pop" trigger={i}><Text style={s.sparkText}><MojiInline s={sp.text ?? ''} size={26} /></Text></Ev></Ev>
        {sp.poll && livePoll ? <LivePoll key={sp.id} id={sp.id} poll={sp.poll as any} vote={vote} mine={sp.by === 'me'} onVote={k => st.vote(sp.id, k)} onCount={(va, vb) => useSocial.setState(s => ({ sparks: s.sparks.map(x => (x.id === sp.id && x.poll ? { ...x, poll: { ...x.poll, va, vb } } : x)) }))} /> : sp.poll ? (
          <Ev key={sp.id} motionKey="glow.blink_poll" kind="rise" style={s.poll}>
            <Text style={{ fontWeight: '700', fontSize: vfs(16), textAlign: 'center', marginBottom: 10, color: C.ink }}>{sp.poll.q}</Text>
            {(['a', 'b'] as const).map(k => { const n = k === 'a' ? sp.poll!.va : sp.poll!.vb; const tot = sp.poll!.va + sp.poll!.vb; return (
              <Pressable accessibilityRole="button" key={k} onPress={() => st.vote(sp.id, k)} style={s.pollOpt} accessibilityState={{ selected: vote === k }} accessibilityLabel={`Vote ${k === 'a' ? sp.poll!.a : sp.poll!.b}${vote ? `, ${Math.round((n / tot) * 100)}%` : ''}`}>
                {vote ? <View style={[s.pollFill, { width: `${(n / tot) * 100}%`, backgroundColor: vote === k ? C.lime : C.violetSoft }]} /> : null}
                <Text style={{ fontWeight: '700', flex: 1, color: C.ink }}>{vote === k ? <><SkyGlyph name="check" off="✓" size={14} /> </> : ''}{k === 'a' ? sp.poll!.a : sp.poll!.b}</Text>
                {vote ? <Text style={{ fontWeight: '700', color: C.ink }}>{Math.round((n / tot) * 100)}%</Text> : null}
              </Pressable>); })}
          </Ev>
        ) : null}
        <AddYoursCard spark={sp} />
        <BlinkStickers sparkId={sp.id} mine={sp.by === 'me'} />
      </View></View>
      {online() && viewersOn && sp.by !== 'me' ? <Ev motionKey="glow.quick_reactions" kind="rise" style={[s.sparkReact, { bottom: ins.bottom + 20 }]}>
        {useSocial.getState().reactionPack.slice(0, 6).map(id => (
          <Pressable accessibilityRole="button" key={id} disabled={sent !== null} accessibilityState={{ selected: sent === id, disabled: sent !== null }} onPress={() => reactTo(sp.id, String(sp.by), id)} style={[s.sparkMoji, sent === id && { backgroundColor: 'rgba(200,244,90,0.3)' }]} accessibilityLabel={`${$t('app.chat.SendFx.react', 'React')} ${reactionName(id)}`}><VibeMoji id={id} size={34} /></Pressable>
        ))}
      </Ev> : null}
      {closed && !looking ? <ClosedBlink key={sp.id} id={sp.id} left={closed.left} sec={closed.sec} onOpen={o => { useSocial.setState(s => ({ sparks: s.sparks.map(x => (x.id === sp.id ? { ...x, limit: { ...(x as any).limit, left: o.left } } : x)) })); setOpened({ id: sp.id, mediaUrl: o.mediaUrl }); }} /> : null}
      <SparkExtras id={sp.id} to={String(sp.by)} mine={sp.by === 'me'} bottom={rowsAt} glow={simple} tight={tight} onHeight={h => { if (!held) setRows(h); }} onSent={m => setSentMsg(m)} onTyping={setHeld} />
      {sentMsg ? <Text style={[s.sentT, { bottom: ins.bottom + 196 }]}>{sentMsg}</Text> : null}
      {sent ? <Mo motionKey="glow.r72_blinks_stories_reaction_float_up" now trigger={sent} style={[s.sentT, { bottom: ins.bottom + 84 }]}><Text style={{ color: '#fff', fontWeight: '700', textAlign: 'center' }}>{sayWith($t('app.screens.Social.reaction_sent_to', "Reaction sent to {x}"), c.name.split(' ')[0])}</Text></Mo> : null}
      {online() && sp.by !== 'me' && !sent && !(simple && viewersOn) ? <Pressable hitSlop={{ top: 4, bottom: 4, left: 12, right: 12 }} onPress={() => chat.newConv([sp.by], undefined, 'glow').then(cv => navigation.navigate('ChatRoom', { id: cv.id })).catch((e: any) => flash(e?.message || $t("app.ux6.chat_failed", "Couldn't open the chat. Try again."), 'err'))} style={[s.replyChat, { bottom: ins.bottom + 84 }]} accessibilityRole="button"><Icon name="chat" size={16} color="#fff" /><Text style={{ color: '#fff', fontWeight: '700' }}>{$t("app.screens.Social.reply_in_chat", "Reply in Chat")}</Text></Pressable> : null}
    </View>
  );
}


const s = liveSheet(() => StyleSheet.create({
  stageVeil: { position: 'absolute', left: 0, right: 0, bottom: 0, paddingHorizontal: vsp(18), paddingTop: vsp(48), paddingBottom: S.lg }, stageVeilName: { color: '#fff', fontWeight: '800', fontSize: vfs(18) }, stageVeilText: { color: 'rgba(255,255,255,0.85)', fontSize: vfs(13), marginTop: 2 },
  niMenu: { marginHorizontal: S.md, marginBottom: 10, borderRadius: 14, borderWidth: 1, borderColor: C.line, backgroundColor: C.bg },
  niRow: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingHorizontal: S.md, paddingVertical: vsp(11) }, niT: { fontWeight: '700', color: C.ink, flex: 1 },
  canvasCap: { fontSize: vfs(30), fontWeight: '700', textAlign: 'center', letterSpacing: -0.8, textShadowColor: 'rgba(0,0,0,0.45)', textShadowRadius: 12, textShadowOffset: { width: 0, height: 2 } },
  logo: { fontSize: vfs(26), fontWeight: '700', letterSpacing: -1, color: C.ink },
  topCard: { flexDirection: 'row', alignItems: 'center', gap: S.sm, backgroundColor: C.surface, borderRadius: 28, paddingHorizontal: vsp(10), paddingVertical: S.sm, marginBottom: S.lg, borderWidth: 1, borderColor: C.line },
  hello: { fontSize: vfs(28), fontWeight: '700', letterSpacing: -0.6, color: C.ink },
  addSpark: { position: 'absolute', right: -2, bottom: -2, width: 24, height: 24, borderRadius: 12, backgroundColor: C.lime, alignItems: 'center', justifyContent: 'center', borderWidth: 2, borderColor: C.bg },
  sparkRing: { width: 66, height: 66, borderRadius: 33, padding: vsp(3) }, sparkInner: { flex: 1, borderRadius: 33, backgroundColor: C.bg, alignItems: 'center', justifyContent: 'center' },
  sparkName: { textAlign: 'center', fontSize: vfs(11), fontWeight: '700', marginTop: 6, color: C.ink },
  search: { flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 50, borderRadius: 18, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, paddingHorizontal: S.lg, marginBottom: S.lg },
  oneQ: { flexDirection: 'row', alignItems: 'center', gap: S.md, padding: vsp(14), borderRadius: R.md, marginTop: S.lg },
  thought: { minHeight: 220, padding: S.xl, justifyContent: 'center' }, thoughtT: { color: '#fff', fontSize: vfs(22), fontWeight: '700', letterSpacing: -0.5, lineHeight: 29 },
  playBadge: { position: 'absolute', top: 12, left: 12, flexDirection: 'row', alignItems: 'center', gap: S.xs, backgroundColor: 'rgba(18,15,36,0.55)', borderRadius: R.pill, paddingHorizontal: vsp(10), paddingVertical: vsp(5) },
  dots: { position: 'absolute', bottom: 12, alignSelf: 'center', flexDirection: 'row', gap: S.xs }, dot: { width: 6, height: 6, borderRadius: 3, backgroundColor: 'rgba(255,255,255,0.5)' },
  picker: { flexDirection: 'row', justifyContent: 'space-between', marginHorizontal: S.md, marginTop: 10, padding: vsp(6), borderRadius: R.pill, backgroundColor: C.bg, borderWidth: 1, borderColor: C.line },
  pickItem: { alignItems: 'center', padding: S.xs, borderRadius: R.md },
  cIn: { flex: 1, height: tall(40), borderRadius: 20, backgroundColor: C.bg, paddingHorizontal: vsp(14), fontWeight: '600', color: C.ink },
  topBtn: { position: 'absolute', width: 44, height: 44, borderRadius: R.pill, backgroundColor: 'rgba(0,0,0,0.4)', alignItems: 'center', justifyContent: 'center' },
  reelTop: { position: 'absolute', left: 16, right: 16, flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center' }, reelTitle: { color: '#fff', fontWeight: '700', fontSize: vfs(24), letterSpacing: -0.6 },
  rail: { position: 'absolute', right: 16, gap: 18, alignItems: 'center' }, railBtn: { width: 50, height: 50, borderRadius: 25, alignItems: 'center', justifyContent: 'center' }, railBtnS: { width: 44, height: 44, borderRadius: R.pill },
  reelInfo: { position: 'absolute', left: 18, right: 84, bottom: 120 }, followBtn: { borderWidth: 1.5, borderColor: '#fff', borderRadius: R.pill, paddingHorizontal: S.md, paddingVertical: vsp(5), minHeight: 36, justifyContent: 'center' },
  bigPlay: { width: 84, height: 84, borderRadius: 42, backgroundColor: 'rgba(0,0,0,0.45)', alignItems: 'center', justifyContent: 'center' }, smallBtn: { position: 'absolute', left: 16, minHeight: 36, paddingHorizontal: S.md, borderRadius: 18, justifyContent: 'center', backgroundColor: 'rgba(0,0,0,0.5)' },
  burst: { position: 'absolute', top: '38%', alignSelf: 'center' },
  chainPill: { flexDirection: 'row', alignItems: 'center', gap: S.xs, backgroundColor: C.lime, paddingHorizontal: vsp(10), height: tall(30), borderRadius: 15, marginRight: S.sm },
  progBg: { flex: 1, height: 3, borderRadius: 2, backgroundColor: 'rgba(255,255,255,0.35)', overflow: 'hidden' }, progFg: { height: 3, backgroundColor: '#fff' },
  burstSmall: { position: 'absolute', top: '35%', alignSelf: 'center' },
  replyChat: { position: 'absolute', right: 16, flexDirection: 'row', alignItems: 'center', gap: 6, backgroundColor: 'rgba(18,15,36,0.7)', paddingHorizontal: vsp(14), paddingVertical: vsp(9), borderRadius: R.pill },
  sparkCenter: { position: 'absolute', top: '30%', left: 24, right: 24, alignItems: 'center' }, sparkText: { color: '#fff', fontSize: vfs(30), fontWeight: '700', textAlign: 'center', letterSpacing: -0.8 },
  poll: { marginTop: S.xl, width: '100%', backgroundColor: C.surface, borderRadius: 24, padding: S.lg },
  pollOpt: { minHeight: 48, paddingVertical: S.xs, borderRadius: R.md, borderWidth: 1, borderColor: C.line, marginTop: S.sm, flexDirection: 'row', alignItems: 'center', paddingHorizontal: vsp(14), overflow: 'hidden' },
  pollFill: { position: 'absolute', left: 0, top: 0, bottom: 0 },
  sparkReact: { position: 'absolute', left: 16, right: 16, flexDirection: 'row', justifyContent: 'space-between', backgroundColor: 'rgba(18,15,36,0.55)', borderRadius: R.pill, padding: vsp(6) },
  sparkMoji: { padding: S.xs, borderRadius: 20 }, sentT: { position: 'absolute', alignSelf: 'center', color: '#fff', fontWeight: '700', backgroundColor: 'rgba(18,15,36,0.7)', paddingHorizontal: vsp(14), paddingVertical: S.sm, borderRadius: R.pill, overflow: 'hidden' },
  swatch: { width: 40, height: 40, borderRadius: 14, borderWidth: 2, borderColor: 'transparent' },
  notice: { flexDirection: 'row', gap: S.sm, padding: S.md, borderRadius: R.md, backgroundColor: skyTint('#FFF4EA'), marginVertical: S.md },
}));
/** #366: text posts can be 16:9 / 9:16 (shown as 4:5 in the feed, like tall photos) / 1:1 / 4:5. */
const thoughtAr = (a?: string) => a === '16:9' ? { aspectRatio: 16 / 9, minHeight: 0 } : a === '1:1' ? { aspectRatio: 1, minHeight: 0 } : a === '4:5' || a === '9:16' ? { aspectRatio: 4 / 5, minHeight: 0 } : null;

/** L1146 Long Thought (features.longThoughts, OFF): a long thought shows its first lines with "Read more" that opens it in place. Off: the whole text, as before. */
function ThoughtText({ text, style }: { text: string; style: any }) {
  const on = useSwitch('longThoughts'); const [open, setOpen] = useState(false);
  if (!on || !foldsLong(text)) return <Text style={style}><MojiInline s={text} size={30} /></Text>;
  return (<>
    <Text style={style} numberOfLines={open ? undefined : FOLD_LINES}><MojiInline s={text} size={30} /></Text>
    <Text style={[style, { fontSize: vfs(15), lineHeight: 22, marginTop: S.sm, textDecorationLine: 'underline' }]} onPress={() => setOpen(o => !o)} accessibilityRole="button">{open ? $t('app.components.LongThought.less', 'Show less') : $t('app.components.LongThought.more', 'Read more')}</Text>
  </>);
}
