import { turn } from '../../lib/rtl';
import { TwoSides } from '../../components/TwoSides';
import { many as nOf } from '../../lib/plural';
import { withParams } from '../../components/RouteGuard';
import { SmallPic } from '../../components/SmallPic';
import { vfs, vsp } from '../../theme/tokens';
import { payTitle, usePayShown } from '../../lib/payShown';
import { MotionArt } from '../../components/MotionArt';
import { ElderOffer, useElderVoice } from '../ElderMode';
import { FamilyBoard, SeasonCard } from '../NextParts'; import { FestivalDay } from '../../components/FestivalDay';
import { MovingAsk, PaperScan, PlayOnceRow } from '../PaperAndMore';
import { MsgActs } from '../MsgActs'; import { WordLinkBar } from '../../screens/CommentLinks';
import { allMembers, memberTotal, memberWords, useGroupNames } from '../groupMembers';
import { DragShare } from '../DragShare';
import { asFileName, saveText } from '../../lib/savePng';
import { placeNow } from '../../lib/placeNow';
import { useSectionsOpen } from '../../lib/sectionsOpenStore';
import { askPlace } from '../../lib/placePerm';
import { collect } from '../backup';
import { pageSideOpen } from '../../lib/sides';
import { confirm } from '../../lib/dialog';
import { QuoteCard } from '../QuoteCard';
import { ShopCards } from '../ShopCards'; import { isShopCard } from '../../lib/shopHush';
import { ShopOrderCard } from '../ChatOrder';      // shopInHush (OFF): a store's products as one card to swipe, and the live order card
import { toBox, fromBox } from '../../lib/mojiText';
import { useShallow } from 'zustand/react/shallow';
import { useChatModules } from '../../screens/LoopChat';
import { useStyles } from '../../theme/useStyles';
import { speakUp } from '../../lib/speakUp';
import { inkOn } from '../../lib/contrast';
import { t as $t, useSwitch } from '../../lib/config'; import { billPage } from '../../lib/bills';
import { clockTime, date as dayText, rupees, dateTime, num } from '../../lib/locale';
import { useDesk, DeskChats } from '../WebDesk';
import { StatusMark } from '../StatusMark';
import { markStyle } from '../../lib/statusMarks';
import { canNote } from '../../lib/plans';
import { same, scope } from '../../lib/accountScope';
import { AddToPlans, EventPick } from '../EventShare';
import { Seals } from '../../components/Seals';
import { ChatSafety, hasSafety, useChatSafety } from '../ChatSafety'; import { block } from '../../lib/blocked'; import { blockAndReport } from '../../lib/blockReport';
import { bubbleLook, chatRowLook } from '../../theme/designLook'; import { design, partOf } from '../../theme/designs'; import { isDark } from '../../theme/appearance';   // R110 bubbles
import { PlannedStrip } from '../PlannedStrip'; import { ChatHelp, FriendsMay, WhoBegins } from '../../handy/live/Chat'; import { GroupHelp } from '../../handy/live/Group';
import { BoardBar, useBoardOn } from '../Board';
import { useScreenGuard } from '../../lib/useScreenGuard';
import { gamesOn } from '../../lib/games';
import { downloadPdf } from '../../lib/downloadPdf';
import { keyChangedWarning } from '../keyPins';
import { Rise, Mo } from '../../lib/motionKit';
import { R, S, LOOK } from '../../theme/tokens';
import { ListSkeleton, PressScale } from '../../lib/motion';
import React, { useEffect, useLayoutEffect, useRef, useState, useMemo } from 'react';
import { CollapsibleSection, SectionsToolbar } from '../../components/Collapsible';
import { TrayGrid } from '../TrayGrid';
import { trayTiles, sectionOn, loadHidden, saveHidden, toggled } from '../trayTools';
import { sectionShownByAdmin } from '../../lib/sectionsOpen';
import { HushSponsoredRow } from '../../components/Sponsored';
import { scamTip } from '../scamTips';
import { GroupWelcome } from './GroupInfo';
import { useChatLists } from '../chatLists';
import ChatListV2 from './ChatListV2';
import ChatListSimple from './ChatListSimple';
import NewChatSimple from './NewChatSimple';
import { SwipeToReply } from '../../components/SwipeRow';
import { buzz } from '../../lib/comfort';
import { cancels } from '../../lib/swipeRules';
import { isSimple, useSimple } from '../../lib/simple';
import { tabAlias } from '../../lib/tabs';
import { useRecentReactions, quickReactions } from '../recentReactions';
import { DUR } from '../../theme/motionTokens';
import { CallPlanCard } from '../CallPlanCard';
import { useComposerDraft, hasComposerDraft } from '../composerDraft';
import { chipAbove, dayWords, firstUnread } from '../roomMarks';
import { Tip } from '../../components/Tip';
import { ChatExceptions } from '../cat10kCards';  // CAT10K M024/M026 per-chat rows
import { FadeInUp, Fx, useMotion, reduceMotion } from '../../lib/motion';
import { Ev, Leaving, useLeave } from '../../lib/motionEvent';
import { lexText } from '../../lib/lexicon';
import { View, Text, Pressable, ScrollView, Image, TextInput, StyleSheet, Platform, KeyboardAvoidingView, Keyboard, ActivityIndicator, RefreshControl, LayoutAnimation } from 'react-native';
import { chatWords, hasLock } from '../../lib/encryptionWords';
import { useMyKey } from '../useMyKey';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useSkyline } from '../../theme/skylineHooks';
import { loopWorn } from '../../theme/skyline';
import { bigFaces, LOOP_ROW, ON_SUN, roomShapes, SUN } from '../loopRoom'; import { LoopPrint } from '../../engines/LoopPrint'; import { nightInk, NightFace, NightSheet, useNight } from '../night/NightKit';
import { SkyGlassGround } from '../../components/SkyGlassGround';   // Skyline check #8: the floating tab bar
import { LinearGradient } from 'expo-linear-gradient';
import * as LocalAuthentication from 'expo-local-authentication';
import { pickProblem } from '../../lib/fileKind';
import { DocFile } from '../DocFile';
import * as DocumentPicker from 'expo-document-picker';
import { AccessibilityInfo, AppState, useWindowDimensions } from 'react-native';
import { nearScreen } from '../../lib/nearScreen';
import { mentionAbove } from '../../lib/mentionJump';
import { forEach, outcome, stillThere, toggle } from '../../lib/multiSelect';
import { TheirSnapScore } from '../SnapScore';
import { FarRow, RowPlace, StillRow } from '../FarRow';
import { useRoomFoot, useSideFree } from '../../lib/rajiSide';
import { retry as retrySend, useOutbox } from '../../lib/outbox';
import { currentUploadMax } from '../../lib/uploads';
import { sizeLabel } from '../../lib/uploadLoop';
import { useSession } from '../../lib/api';
import { useLimit, useDefaults, useConfig } from '../../lib/config';
import { useNavigation } from '@react-navigation/native';
import { checkout } from '../../screens/Money2';
import { ADDON_ENTRIES } from '../../screens/extras/index';
import { CC, AQUA, BUBBLE_THEMES, MOOD_BUBBLES } from '../theme';
import { ChatIcon } from '../ChatIcon';
import { inAlbumAfterFirst, albumRun } from '../albums';
import { BubbleMoji } from '../BubbleMojiView';
import { CHAT_REACTIONS } from '../bubblemoji';
import { FavMojis, useMojiFavsOn } from '../FavMojis';
import { ReactionSheet } from '../../components/ReactionSheet';
import { SuggestBar, stickerToken, parseSticker } from '../../components/SuggestBar';
import { ToneMoji } from '../ToneMoji';
import { StickerStudio, StickerView, useStickersOn } from '../../components/StickerStudio';
import { customToken, parseCustom } from '../../lib/stickerRules';
import { shortWords } from '../shortWords'; import { lastLine } from '../lastLine'; import { CANT_OPEN } from '../../lib/encryptionWords';
import { hasOwnControls, pressableWords } from '../ownControls';
import { gestureOn, heartable, tapper } from '../messageGestures';
import { HEART_MOJI } from '../bubblemoji';
import { MessageInfo } from '../MessageInfo';
import { MsgMenu } from '../MsgMenu';
import { rajiMay } from '../../lib/msgMenu';
import { rowSig } from '../../lib/draftMsg';
import { useRajiMine } from '../../lib/rajiMine';
import { EditHistory, EditNotice, forwardedWords } from '../EditHistory';
import { behindLock, starBox } from '../starRules';
import { RichText, TokenCard, parseToken, tok, SLASH, runSlash, smartReplies, suggestOn, useChatPrefs } from '../smart';
import { EngineTray } from '../../engines/Touch';
import { guardWords } from '../../engines/guard'; import { mojiName } from '../../components/MojiText';
import { readBubble } from '../../engines/palette';
import { CatchUpRow } from './HushCatchUp';
import { CatchMeUpBar } from './CatchMeUp';
import { SMART, isSmart, inSmart, smartOn } from '../smartFolders';
import { extraFolders, folderOf, kindName } from '../groupKinds';
import { autoFolders } from '../autoFolders';
import * as Speech from 'expo-speech';
import * as Clipboard from 'expo-clipboard';
import { polish, phrasebook } from '../textTools';
import { useFeature as useFlag } from '../../lib/config';
import { planLine } from '../../ideas/rules';
import { mayGoPlain, shutBefore } from '../sealGate';
import { PartEnd } from '../PartEnd';
import { sealedSupported, sealedReadyFor, startSealed, decideDevice, deviceSnapshot, NewDeviceError, type PendingDevice } from '../sealed/machine';
import { unverifiedSenderNote, groupDeviceLines, keyStateNote } from '../keyPins';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { INK_ON_LIGHT } from '../../theme/tokens';
import { suggest as hinglish, apply as applyHinglish } from '../../lib/hinglish';
import { suggest as tanglish } from '../../lib/tanglish';
import { suggest as indic, SCRIPTS, type Script } from '../../lib/indicTyping';
import * as Location from 'expo-location';
import { chatLink, popOut } from '../../components/WebExtras';
import { useGivenFiles } from '../useGivenFiles';
import { deskEnter } from '../../lib/deskEnter';
import { CScreen, CTop, CHeader, CIconBtn, CAvatar, faceR, CCard, CBtn, CChip, CRow, CInput, CNotReady, CToggle, useSideRoom, useCToast, ct, when, hue } from '../ui';
import { FieldRow } from '../../components/FieldRow';
import { useChat, useChatParts, chat, Conv, Msg, Status } from '../useChat';
import { peopleRows } from '../people';
import { BackupNudge } from './ChatBackup'; import { OldChatRows } from './OldChats';
import { AvatarStickers, GoToDate } from '../ChatExtras';
import { MojiKeyButton, MojiKeyboard, MojiPreview, useMojiField } from '../../components/MojiKeyboard';
import { FriendRings } from '../FriendRings';
import { EffectBar, FxRain, FxText, hover, MOOD_REACT_MOJI, MoodBurst, MoodQuickBar, MoodQuote, MoodRow, SendFx, useFxAgain, useFxOpen, useHushed } from '../SendFx';      // LoopVib Chat effects engine (owner 26 Dec; chatMoodSet / chatSendFx / chatRoomMood, OFF)
import { RoomMoodBadge, RoomMoodPicker, RoomMoodWall, useRoomBubble } from '../RoomThemePicker';
import { isOpened } from '../../lib/sendFxRule';
import { MoodLine } from '../MoodText';
import { MoodEmoji } from '../../components/MoodEmoji';
import { useMoodSetOn } from '../../lib/moodGates';
import { hasMoodToken, isHideFx, moodPlain, type EffectId } from '../../lib/moodSet';
import { GifPicker } from '../GifPicker';
import { PhotoStickers, PollPic, PollPics } from '../../screens/SocialMore'; import { keptPrivate, ListenBar, ListenStart, PrivateNote, PrivateRow, SecretRow } from '../MoreChat'; import { QuizPick, QuizSays, quizWord } from '../../screens/MoreParts'; import { quizBody } from '../../lib/moreParts'; import { isPhotoSticker, picsFor } from '../../lib/socialMore';
import { useFeature, useT, useShownLang } from '../../lib/config';
import { composeChips } from '../composeChips';
import { switchModule } from '../../components/ModuleSwitch';
import { online, call } from '../../lib/api';
import { onEvent, useRealtime, typingIn } from '../../lib/realtime';
import { watchConv } from '../useChat';
import { viewOnceChoice, isSealedOnce, canShowOnce, mayCopyOrForward, onceMediaHidden } from '../sealedOnce';
import { SealedOnceView } from '../SealedOnceView';
import type { SealedFile } from '../sealMediaCore';
import type { ToSeal } from '../sealMedia';
import { keepPlace } from '../../lib/chatSync';
import { useVoiceRecorder } from '../VoiceNote';
import { VoiceBubble } from '../MsgExtras';
import { Vanishing, VanishRow } from '../../components/engines/Vanish';
import { cleanNote } from '../../lib/soundNative';
import { useCovered, withVault } from '../../components/VaultGate';
import { DuetToggle, DuetAsk } from '../Duet';
import { MsgTranslate, useTranslates, openChatFile, useChatTranslate, TR_LANGS } from '../MsgExtras';
import { okToUploadNow } from '../../lib/netWarn';
import { useShown, useVault, useVaultForCounts, useVaultIds, vaultNow } from '../vault';
import { quietKeyboard } from '../../lib/quietKeyboard';
import { shownChat } from '../../lib/vaultRules';
import { hushUnreadChats } from '../../lib/counts';
import { uploadPicked, pickMany, type PickedMedia } from '../../lib/media';
import { opening } from '../../lib/ownWindow';
import { MarkupSheet, type PickedPhoto } from '../MarkupSheet';
import { VideoTrimSheet } from '../VideoTrimSheet';
import { multiMax, MULTI_DEFAULT_MAX } from '../../lib/multiSend';
import { ChatMediaBubble, RoundVideo, isMediaAtt, mediaKind, useMediaViewer } from '../media';
import { SealedBubble } from '../SealedBubble';
import { TeamInboxBar } from './BizInbox';
import { BizBar } from './BizShopKeep'; import { AskFileChip, FileAskLine, useNicknames } from '../ChatParts'; import { ScamWarn } from '../../components/ScamShield';
import { OrderCard, SplitCard, UpiAsk, UpiCard } from '../MoneyCards';
import { DishTable, TableChip } from '../../components/engines/live27/shop';
import { LiveAsk, LiveCard, useLiveHere } from '../LiveLocation';
import { PlaceAsk } from '../PlaceAsk';
import { ThingCard, ThingsPick, useThings } from '../Things'; import { isThing } from '../../lib/chatThings'; import { GoChips } from '../ChatGo';
import { ChatLooks, TouchInvite } from '../../components/engines/live27/roadChat';
import { KiteDoor, KiteInvite } from '../../components/engines/live27/homeChat';
import { rupeesOf } from '../../lib/bizShopRules';
import { BizCard } from '../BizCard';
import { BizApiBar } from '../BizApiBar';
import { openInApp } from '../webKeys';
import { useWebKeys } from '../useWebKeys';
import { useNetInfo } from '@react-native-community/netinfo';
import { Wallpaper, WallpaperPicker } from '../Wallpaper';
import { SkyPick, SkyWall, useSky } from '../SkyWall';
import { glassOf } from '../../lib/sky';
import { keyboardLook } from '../../theme/appearance';
import { useTypingLook } from '../../lib/typingTheme';
import { useOwn, useOwnLook, useOwnWord } from '../../lib/own';
import { facesOf } from '../../lib/ownLook';
import { TalkFaces } from '../TalkFaces';
import { TalkTogether, TalkWays } from '../TalkWays';
import { useHushPrefs, FONT_SCALE } from '../hushPrefs';
import { OrderStrip } from '../OrderStrip';
import { appTextScale } from '../../theme/appearance';

export function SignInNeeded({ navigation }: any) {
  const sky = useSkyline('hush');   // no green under Skyline (moji 42 has a green check): the lock icon in the Hush accent
  return (
    <CScreen scroll={false} grow><CTop title={$t("app.chat.screens.Chats.hush", "Hush")} />
      <View style={{ flex: 1, justifyContent: 'center' }}>{/* owner 20 Dec: the card in the middle, not stuck under the header */}
      <CCard style={{ alignItems: 'center', gap: 10, paddingVertical: vsp(30) }}>
        {sky ? <View style={{ width: 72, height: 72, borderRadius: 36, backgroundColor: CC.tealSoft, alignItems: 'center', justifyContent: 'center' }}><ChatIcon name="lock" size={34} color={CC.teal} /></View> : <BubbleMoji id={42} size={72} />}<Text style={ct.h3}>{$t("app.chat.screens.Chats.hush_needs_your_id", "Hush needs your @ID")}</Text>
        <Text style={[ct.small, { textAlign: 'center' }]}>{$t("app.chat.screens.Chats.sign_in_to_see_your_chats", "Sign in to see your chats.")}</Text>
        <CBtn title={$t("app.chat.screens.Chats.sign_in_with_otp", "Sign in with OTP")} icon="key" onPress={() => navigation.navigate('SignIn')} />
      </CCard>
      </View>
    </CScreen>
  );
}

const FOLDERS = [['all', 'All'], ['unread', 'Unread'], ['pinnedf', 'Pinned'], ['mutedf', 'Muted'], ['friends', 'Friends'], ['family', 'Family'], ['work', 'Work'], ['groups', 'Groups'], ['requests', 'Requests']] as const;
const noteRing = () => faceR(48) + (faceR(48) > 4 ? 4.5 : 0);   // the note picture's own corner plus the ring around it, so it fits in every design
export function ChatList(props: any) {
  const desk = useDesk(), open = useRef<any>(null);
  useEffect(() => { const p = open.current; if (desk || !p) return; open.current = null; if (props.navigation.isFocused?.() !== false) props.navigation.navigate(p.name, p.params); }, [desk]);      // the window became narrow: the open chat stays open, as a page
  if (desk) return <DeskChats navigation={props.navigation} List={ChatListInner} Room={ChatRoom} New={NewChat} onPane={p => { open.current = p; }} />;   // owner 15 Dec: desktop-chat layout on a wide browser (webDesk, OFF)
  return <ChatListInner {...props} />;
}
function ChatListInner(props: any) {
  // Owner order (7 Dec): the modern list behind features.appLayoutV2 (OFF keeps the classic list exactly as before).
  const v2 = useConfig(c => (c.cfg.features as any)?.appLayoutV2 === true); const [classic, setClassic] = useState(false); const simple = useSimple();
  if (simple) return <ChatListSimple navigation={props.navigation} />;   // owner 13 Dec: one list with requests, archive and the hold menu; no "Classic view"
  if (v2 && !classic && online()) return <ChatListV2 navigation={props.navigation} onClassic={() => setClassic(true)} />;
  return <ChatListClassic {...props} />;
}

export function ChatListClassic({ navigation }: any) {
  const skyL = useSkyline('hush'); const skyList = skyL && !loopWorn() ? { backgroundColor: skyL.glass ? skyL.glass.fill : skyL.c.surface, borderRadius: skyL.radius.card, paddingHorizontal: skyL.space.l, paddingVertical: skyL.space.xs, borderWidth: skyL.glass ? 1 : 0, borderColor: skyL.glass ? skyL.glass.line : skyL.c.line, overflow: 'hidden' as const } : null;   // R190: one card for the rows
  const s = useStyles(make_s, 'chat.Chats.s');
  const st2 = useStyles(make_st2, 'chat.Chats.st2');
  const [drawn, setDrawn] = useState(30);   // a long list is drawn as you scroll
  const sideRoom = useSideRoom();
  const st = useChatParts('convs', 'error', 'ready', 'statuses'); const tr = useT(); const [f, setF] = useState<string>('all'); const [sortBy, setSortBy] = useState<'recent' | 'unread' | 'name'>('recent'); const myLists = useChatLists(x => x.lists); const [addingList, setAddingList] = useState<string | null>(null); useEffect(() => { useChatLists.getState().load(); }, []); const prefs = useChatPrefs(); const [showArch, setShowArch] = useState(false); const lookCz = useConfig(c => (c.cfg.features as any)?.lookCompact === true); const lean = isSimple() || lookCz; const [fMore, setFMore] = useState(false);   // simple first: list tools sit behind More
  const shown = useShown(); const vaultIds = useVaultForCounts() ?? []; const vaultOn = useFeature('hiddenVault'); const [menu, setMenu] = useState<Conv | null>(null); const popOn = useFeature('webPopOut') && Platform.OS === 'web'; const splitOn = useFeature('webSplitView') && Platform.OS === 'web'; const wide = useWindowDimensions().width >= 1000; const [side, setSide] = useState<string | null>(null); const pickOn = useConfig(x => (x.cfg.features as any).chatMultiSelect === true); const [picked, setPicked] = useState<string[] | null>(null); const [bulkBusy, setBulkBusy] = useState(false); const { toast: vToast, show: vShow } = useCToast();   // R72 multi-select (OFF)
  // one-time migration: chats archived locally (old useChatPrefs) move to the server-side archive
  useEffect(() => { if (!online() || !prefs.archived.length || !st.convs.length) return; const ids = prefs.archived.filter(id => st.convs.some(c => c.id === id && !c.archived)); useChatPrefs.setState({ archived: [] }); ids.forEach(id => chat.archive(id, true).catch(() => {})); }, [st.convs.length]);
  const feats = useConfig(c => c.cfg.features) as any; const own = useOwn(), word = useOwnWord(), noFaces = useOwnLook().facesOff === true;
  if (!online()) return <SignInNeeded navigation={navigation} />;
  const archived = st.convs.filter(c => c.archived && shown(c.id));
  const smart = smartOn(feats, prefs.smartFolders);   // audit-A H11 (OFF by default)
  const auto = smart ? autoFolders(st.convs.filter(c => shown(c.id)), prefs.noSort) : {};
  const list = st.convs.filter(c => shown(c.id)).filter(c => (showArch ? !!c.archived : !c.archived) && (f === 'requests' ? c.request : !c.request) && (showArch || f === 'all' || f === 'requests' || (isSmart(f) ? inSmart(c, f, prefs.unread.includes(c.id)) : c.folder === f || folderOf(c) === f || (!folderOf(c) && auto[c.id] === f)) || (f === 'groups' && c.group) || (f === 'unread' && (c.unread > 0 || prefs.unread.includes(c.id))) || (f === 'pinnedf' && c.pinned) || (f === 'mutedf' && c.muted)))
    .sort((a, b) => Number(b.pinned) - Number(a.pinned) || (sortBy === 'name' ? a.title.localeCompare(b.title) : sortBy === 'unread' ? b.unread - a.unread : 0) || (b.last?.at ?? 0) - (a.last?.at ?? 0));
  const top = own && !noFaces && f === 'all' && !showArch && !picked ? facesOf(list) : null; const below = top ? top.rest : list; const big = loopWorn() && !top && feats.friendRings !== true && f === 'all' && !showArch && !picked ? facesOf(list, bigFaces(list.length)).faces : [];   // LoopVib names and places (OFF)
  const pk = stillThere(picked, list.map(c => c.id));   // a picked chat that left the list drops out
  const reqs = st.convs.filter(c => c.request).length; const look = chatRowLook(partOf('chats'), isDark('chat'));   // R110: how rows are drawn; the list above decides which
  return (
    <View style={splitOn && wide && side ? { flex: 1, flexDirection: 'row' } : { flex: 1 }}><View style={{ flex: 1 }}>
      <CScreen onNearEnd={() => setDrawn(n => n < list.length ? n + 30 : n)} onRefresh={() => Promise.all([chat.loadAll(), chat.refreshConvs()])}>
        <CTop title={own ? word('talks', 'Chats') : tr('nav.Chats', 'Hush')} sub={(() => { const u = hushUnreadChats(st.convs, vaultIds); const on = st.convs.filter(c => !c.group && c.members[0]?.lastSeen && Date.now() - c.members[0].lastSeen! < 120_000).length; return [u ? nOf(u, $t('app.chat.screens.Chats.n_unread_1', '{n} unread chat'), $t('app.chat.screens.Chats.n_unread', '{n} unread chats')) : st.ready ? $t('app.chat.screens.Chats.caught_up', 'All caught up') : null, on ? $t('app.chat.screens.Chats.n_online', '{n} online now').replace('{n}', num(on)) : null].filter(Boolean).join(' · '); })()} onTitleLongPress={vaultOn ? () => navigation.navigate('HushVault') : undefined} right={<View style={{ flexDirection: 'row', gap: S.sm }}>{loopWorn() ? null : <CIconBtn name="search" label={$t("app.chat.screens.Chats.find_messages", "Find messages")} onPress={() => navigation.navigate('ChatSearch')} />}{lean ? null : <CIconBtn name="star" label={$t("app.chat.screens.Chats.starred", "Starred")} onPress={() => navigation.navigate('Starred')} />}</View>} />
        {loopWorn() ? <><FindPill onPress={() => navigation.navigate('ChatSearch')} />{big.length ? <TalkFaces rows={big} marked={prefs.unread} onOpen={c => navigation.navigate('ChatRoom', { id: c.id })} onHold={setMenu} /> : null}</> : null}
        <ElderOffer navigation={navigation} /><FestivalDay side="hush" /><SeasonCard /><BackupNudge navigation={navigation} />
        <Tip id="hush-longpress" app="hush" dark text="Long-press a chat to archive it or move it to your Vault." />
        {/* Notes (vlq #119): one entry per person — their newest Mood; a text Mood shows as a little note bubble above the avatar */}
        {(() => {
          const meAcct = useSession.getState().accounts.find(a => a.id === useSession.getState().activeId); const seen = new Set<string>(); const people: Status[] = [];
          for (const s of [...st.statuses].sort((x, y) => y.at - x.at)) { const k = typeof s.by === 'string' ? 'me' : s.by.id; if (!seen.has(k)) { seen.add(k); people.push(s); } }
          const mine = people.find(s => typeof s.by === 'string'); const others = people.filter(s => typeof s.by !== 'string').slice(0, 12);
          const note = (s?: Status) => (s && s.kind === 'text' && s.text?.trim() ? s.text.trim() : null);
          return (
            <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 10, paddingTop: vsp(6) }} style={{ marginBottom: 14 }}>
              <Pressable onPress={() => (mine ? navigation.navigate('StatusView', { id: mine.id }) : navigation.navigate('StatusCompose'))} style={st2.noteCell} accessibilityRole="button" accessibilityLabel={note(mine) ? `Your note: ${note(mine)}` : 'Leave a note'}>
                <View style={[st2.bubble, !note(mine) && { backgroundColor: CC.tealSoft }]}><Text style={[st2.bubbleT, !note(mine) && { color: CC.teal }]} numberOfLines={2}>{note(mine) ?? '+ Note'}</Text></View>
                <View style={{ padding: vsp(2.5), borderRadius: noteRing(), borderWidth: 2, borderColor: mine ? CC.teal : CC.line }}><CAvatar name={meAcct?.name ?? $t('app.chat.screens.Chats.you', 'You')} h={meAcct?.hue ?? 180} size={48} /></View>
                <Text style={[ct.small, { fontSize: vfs(11), marginTop: S.xs }]} numberOfLines={1}>{$t("app.chat.screens.Chats.your_note", "Your note")}</Text>
              </Pressable>
              {others.map(s => { const by = s.by as Exclude<Status['by'], string>; const t = note(s); return (
                <Pressable key={s.id} onPress={() => navigation.navigate('StatusView', { id: s.id })} style={st2.noteCell} accessibilityRole="button" accessibilityLabel={t ? `${by.name}'s note: ${t}` : `${by.name}'s Mood`}>
                  {t ? <View style={st2.bubble}><Text style={st2.bubbleT} numberOfLines={2}>{t}</Text></View> : <View style={{ height: 34 }} />}
                  <LinearGradient colors={AQUA as any} style={{ padding: vsp(2.5), borderRadius: noteRing() }}><View style={{ backgroundColor: CC.bg, borderRadius: Math.max(0, noteRing() - 2.5), padding: vsp(2) }}><CAvatar name={by.name} h={by.hue} size={46} /></View></LinearGradient>
                  <Text style={[ct.small, { fontSize: vfs(11), marginTop: S.xs }]} numberOfLines={1}>{by.name.split(' ')[0]}</Text>
                </Pressable>); })}
            </ScrollView>);
        })()}
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm }} style={{ marginBottom: S.md }}>
          {FOLDERS.filter(([k]) => !smart || (k !== 'unread' && k !== 'mutedf')).map(([k, l]) => <Ev key={k} motionKey="hush.folders_tabs" kind="pop" when={f === k} trigger={f}><Ev motionKey="hush.requests" kind="pop" when={k === 'requests' && reqs > 0} trigger={reqs}><CChip label={tr(`chat.folder.${k}`, l)} icon={k === 'requests' ? 'shield' : 'folder'} active={f === k} count={k === 'requests' ? reqs : undefined} onPress={() => setF(k)} /></Ev></Ev>)}
          {extraFolders(st.convs.filter(c => shown(c.id) && !c.archived)).map(k => <CChip key={k} label={kindName(k, $t)} active={f === `k_${k}`} onPress={() => setF(f === `k_${k}` ? 'all' : `k_${k}`)} />)}
          {smart ? SMART.map(([k, l]) => <CChip key={k} label={k === 's_unread' ? $t("app.chat.screens.Chats.smart_unread", "Unread") : $t("app.chat.screens.Chats.smart_muted", "Muted")} icon={k === 's_unread' ? 'chats' : 'mute'} active={f === k} onPress={() => setF(k)} />) : null}
          {myLists.map(l => <CChip key={l.id} label={l.name} icon="folder" active={f === l.id} onPress={() => setF(l.id)} />)}
          {lean && !fMore ? <CChip icon="more" label={$t("app.chat.screens.Chats.more", "More")} onPress={() => setFMore(true)} /> : <>{lean ? <CChip icon="star" label={$t("app.chat.screens.Chats.starred", "Starred")} onPress={() => navigation.navigate('Starred')} /> : null}<CChip icon="switch" label={`Sort: ${sortBy === 'recent' ? 'recent' : sortBy === 'unread' ? 'unread first' : 'A–Z'}`} onPress={() => setSortBy(sortBy === 'recent' ? 'unread' : sortBy === 'unread' ? 'name' : 'recent')} />
          {addingList !== null ? <FieldRow style={{ gap: 6 }}><View style={{ width: 140 }}><CInput placeholder={$t("app.chat.screens.Chats.list_name", "List name")} value={addingList} onChangeText={setAddingList} maxLength={24} autoFocus /></View>
            <CChip label={$t("app.chat.screens.Chats.add", "Add")} onPress={() => { const n = addingList.trim(); if (!n) return setAddingList(null); useChatLists.getState().add(n).then(() => setAddingList(null)).catch(e => vShow(e.message)); }} /></FieldRow>
            : <CChip icon="plus" label={$t("app.chat.screens.Chats.new_list", "New list")} onPress={() => setAddingList('')} />}
          {myLists.some(l => l.id === f) ? <CChip icon="close" label={$t("app.chat.screens.Chats.delete_this_list", "Delete this list")} onPress={() => { const id = f; setF('all'); useChatLists.getState().remove(id).then(() => chat.refreshConvs()).catch(e => vShow(e.message)); }} /> : null}</>}
        </ScrollView>
        {st.error ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, marginBottom: S.sm }}><Text style={[ct.small, { color: CC.coral, flex: 1 }]}>{st.error}</Text><CBtn small title={$t("app.chat.screens.Chats.retry", "Retry")} onPress={() => chat.loadAll().catch((e: any) => useChat.setState({ error: e?.message ?? $t('app.chat.screens.Chats.couldn_t_load_chats', 'Couldn’t load chats') }))} /></View> : null}
        {archived.length || showArch ? <CCard onPress={() => setShowArch(!showArch)} style={{ marginBottom: S.sm, padding: S.md, flexDirection: 'row', alignItems: 'center', gap: 10 }}><ChatIcon name="folder" size={18} color={CC.teal} /><Ev motionKey="hush.archive" kind="pop" trigger={archived.length} style={{ flex: 1 }}><Text style={ct.h3}>{showArch ? '← Back to chats' : `Archived (${archived.length})`}</Text></Ev></CCard> : null}
        <CatchUpRow navigation={navigation} />
        {f === 'all' && !showArch && !picked ? <FriendRings list={list} onOpen={c => navigation.navigate('ChatRoom', { id: c.id })} /> : null}
        {top ? <TalkFaces rows={top.faces} marked={prefs.unread} onOpen={c => navigation.navigate('ChatRoom', { id: c.id })} onHold={setMenu} onAdd={() => navigation.navigate('NewChat')} /> : null}
        <Mo motionKey="hush.r72_hush_chats_unread_filter_swap" trigger={f} style={skyList ? [look?.list, skyList] : look?.list}>{below.slice(0, drawn).map((c, i) => <Rise motionKey="hush.chats_list" key={c.id} index={i} style={look?.cell}><ConvRow c={c} first={i === 0} marked={prefs.unread.includes(c.id)} picked={pk ? pk.includes(c.id) : undefined} onPick={() => setPicked(p => toggle(stillThere(p, list.map(x => x.id)), c.id))} onLong={() => setMenu(c)} onPress={() => (splitOn && wide ? setSide(c.id) : navigation.navigate('ChatRoom', { id: c.id }))} />{i === 2 && !look?.cell && !showArch && f !== 'requests' ? <HushSponsoredRow place="hush_inbox" /> : null}</Rise>)}</Mo>
        {f === 'all' && !showArch ? <OldChatRows navigation={navigation} /> : null}
        {look?.cell && list.length > 2 && !showArch && f !== 'requests' ? <HushSponsoredRow place="hush_inbox" /> : null}
        {!st.ready && !st.error ? <ListSkeleton hush rows={5} label={$t("app.chat.screens.Chats.loading_chats", "Loading chats")} /> : null}
        {!list.length && st.ready && !(st.error && !st.convs.length) ? <CCard style={{ alignItems: 'center', gap: 6 }}><BubbleMoji id={120} size={56} /><Text style={ct.h3}>{f === 'requests' ? $t('app.chat.screens.Chats.no_message_requests', 'No message requests') : $t('app.chat.screens.Chats.no_chats_here_yet', 'No chats here yet')}</Text><Text style={ct.small}>{$t("app.chat.screens.Chats.find_friends_by_their_exact_id", "Find friends by their exact @ID.")}</Text>{f === 'requests' ? null : <CBtn small icon="plus" title={$t('app.chat.screens.ChatListSimple.new_chat', 'New chat')} onPress={() => navigation.navigate('NewChat')} />}</CCard> : null}
        <LiveFooter />
      </CScreen>
      {menu ? <View style={[s.sheet, { bottom: 110 }]}>
        <Text style={[ct.h3, { marginBottom: S.sm }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{menu.title}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
          <CChip icon="folder" label={menu.archived ? 'Unarchive' : 'Archive'} onPress={() => { const { id, archived: was } = menu; setMenu(null); chat.archive(id, !was).then(() => vShow(was ? $t('app.chat.screens.Chats.chat_moved_back_to_your_list', 'Chat moved back to your list') : $t('app.chat.screens.Chats.chat_archived', 'Chat archived'), false, () => { chat.archive(id, !!was).catch(e => vShow(e?.message ?? $t('app.chat.screens.Chats.couldn_t_change_the_chat', 'Couldn’t change the chat'), true)); })).catch(e => vShow(e?.message ?? $t('app.chat.screens.Chats.couldn_t_change_the_chat', 'Couldn’t change the chat'), true)); }} />
          {popOn ? <CChip icon="chats" label={$t("app.chat.screens.Chats.pop_out", "Open in a new window")} onPress={() => { const id = menu.id; setMenu(null); popOut(id); }} /> : null}
          {pickOn ? <CChip icon="check" label={$t("app.chat.screens.Chats.select", "Select")} onPress={() => { const id = menu.id; setMenu(null); setPicked([id]); }} /> : null}
          {vaultOn ? <CChip icon="ghost" label={$t("app.chat.screens.Chats.move_to_vault", "Move to Vault")} onPress={() => { const id = menu.id; setMenu(null); useVault.getState().hide(id).then(() => vShow('Moved to your Hidden Vault')).catch(e => { vShow(e?.message ?? $t('app.chat.screens.Chats.couldn_t_move_the_chat', 'Couldn’t move the chat'), true); if (!useVault.getState().open) navigation.navigate('HushVault'); }); }} /> : null}
          <CChip icon="close" label={$t("app.chat.screens.Chats.cancel", "Cancel")} onPress={() => setMenu(null)} />
        </View></View> : null}
      {pk ? <Mo motionKey="hush.r72_hush_chats_bulk_action_bar_rise" now trigger={pk.length > 0} style={[s.sheet, { bottom: 110 }]}>
        <Text style={[ct.h3, { marginBottom: S.sm }]} accessibilityLiveRegion="polite">{pk.length} {$t("app.chat.screens.Chats.selected", "selected")}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
          {([['folder', $t("app.chat.screens.Chats.bulk_archive", "Archive"), (id: string) => chat.archive(id, true)],
            ['mute', $t("app.chat.screens.Chats.bulk_mute", "Mute"), (id: string) => chat.patchConv(id, { muted: true })],
            ['check', $t("app.chat.screens.Chats.bulk_read", "Mark read"), async (id: string) => { prefs.toggleUnread(id, false); }]] as const).map(([icon, label, act]) => (
            <CChip key={label} icon={icon as any} label={label} onPress={() => { if (bulkBusy) return; const ids = pk; setBulkBusy(true);
              forEach(ids, act).then(r => { const o = outcome(r.done, r.failed, label); vShow(o.text, o.bad); if (!r.failed) setPicked(null); }).finally(() => setBulkBusy(false)); }} />))}
          <CChip icon="close" label={$t("app.chat.screens.Chats.cancel", "Cancel")} onPress={() => setPicked(null)} />
        </View></Mo> : null}
      {vToast}
      {own ? null : <Pressable onPress={() => navigation.navigate('NewChat')} style={[s.fab, { right: 18 + sideRoom }]} accessibilityRole="button" accessibilityLabel={$t("app.chat.screens.Chats.new_chat", "New chat")}><LinearGradient colors={AQUA as any} style={s.fabIn}><ChatIcon name="plus" size={26} color="#fff" /></LinearGradient></Pressable>}
    </View>{splitOn && wide && side ? <View style={{ flex: 1.4, borderLeftWidth: 1, borderColor: CC.line }}>{React.createElement('iframe', { src: chatLink(side), title: $t("app.chat.screens.Chats.split_title", "Open chat"), style: { border: 0, width: '100%', height: '100%' } })}</View> : null}</View>
  );
}
/** LoopVib look: the search as a pill on top of the list; it opens the same search page as the button did. */
const FindPill = ({ onPress }: { onPress: () => void }) => <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={$t("app.chat.screens.Chats.find_messages", "Find messages")} style={({ pressed }) => ({ flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 52, borderRadius: R.pill, paddingHorizontal: vsp(18), marginBottom: S.md, borderWidth: 1.5, borderColor: CC.line, opacity: pressed ? 0.7 : 1 })}><ChatIcon name="search" size={20} color={CC.inkSoft} /><Text style={{ color: CC.inkSoft, fontSize: vfs(16) }}>{$t('app.chat.screens.ChatListSimple.search', 'Search')}</Text></Pressable>;
export function ConvRow({ c, first, onPress: open, marked, onLong: hold, picked, onPick }: { c: Conv; first?: boolean; onPress: () => void; marked?: boolean; onLong?: () => void; /** undefined: not picking */ picked?: boolean; onPick?: () => void }) {
  const s = useStyles(make_s, 'chat.Chats.s');
  const picking = picked !== undefined && !!onPick; const onPress = picking ? onPick! : open; const onLong = picking ? onPick : hold;
  const moUnread = useMotion('hush.unread_badge'); const moPin = useMotion('hush.pin_chat'); const moMute = useMotion('hush.mute');
  const moDim = useMotion('hush.r72_hush_chats_chat_row_press_dim'); const draftOn = useConfig(x => (x.cfg.features as any).draftLabel === true); const [draft, setDraft] = useState(false);   // features.draftLabel (OFF): only that there is one, never its words
  useEffect(() => { let live = true; setDraft(false); if (draftOn) hasComposerDraft(c.id).then(d => { if (live) setDraft(d); }); return () => { live = false; }; }, [c.id, draftOn, c.last?.at]);
  const here = useChat(x => x.msgs[c.id]?.[x.msgs[c.id].length - 1]);
  const sky = useSkyline('hush');   // R190 full rebuild: under Skyline the rows sit in one rounded card, split by hairlines
  const other = c.members[0]; const look = chatRowLook(partOf('chats'), isDark('chat')); const tight = useWindowDimensions().width < 360 && design() === 'tiles'; const lc = useFeature('lookCompact');      // 19 Dec compact look: 60 px rows, 44 px faces (lookCompact OFF = today)
  const loop = loopWorn() && !!sky, av = loop ? LOOP_ROW.face : lc ? 44 : look && tight ? Math.min(look.avatar, 40) : look?.avatar ?? 50;
  const fresh = !!(c.unread || marked), hushed = !!c.last && isHideFx(c.last.effect) && c.last.from !== 'me';
  const lastSays = !c.last ? '' : parseToken(c.last.text || '') ? 'Sent a card' : /^\[\[(v|b|s):/.test(c.last.text || '') ? 'Sent a sticker' : lastLine(c.last, here, $t, CANT_OPEN);
  // read out: the name, how many are unread, the last words (never those of a locked chat or a hidden message) and when. Before, only the name was read
  const said = [c.title, fresh && `${$t('app.chat.screens.Chats.smart_unread', 'Unread')} ${c.unread || ''}`.trim(), c.locked ? 'Locked chat' : c.request ? 'Message request' : hushed ? '' : lastSays, c.last && when(c.last.at)].filter(Boolean).join(', ');
  const body = (<>
      {picked !== undefined ? <Mo motionKey="hush.r72_hush_chats_multi_select_check_in" trigger={picked}><View accessible accessibilityLabel={picked ? 'Selected' : 'Not selected'} style={{ width: 24, height: 24, borderRadius: 12, borderWidth: 2, borderColor: picked ? CC.teal : CC.line, backgroundColor: picked ? CC.teal : 'transparent', alignItems: 'center', justifyContent: 'center' }}>{picked ? <ChatIcon name="check" size={14} color={inkOn(CC.teal)} /> : null}</View></Mo> : null}
      {c.group && loop ? <View style={{ width: av, height: av, borderRadius: LOOP_ROW.group, overflow: 'hidden' }}><LoopPrint who={c.id} cols={3} rows={3} /></View> : c.group ? <LinearGradient colors={AQUA as any} style={{ width: av, height: av, borderRadius: 18, alignItems: 'center', justifyContent: 'center' }}><ChatIcon name="friends" color="#fff" fill="rgba(255,255,255,.3)" /></LinearGradient> : <CAvatar name={other?.name ?? c.title} h={other?.hue ?? 180} size={av} uri={other?.avatar} online={!!other?.lastSeen && Date.now() - other.lastSeen < 120_000} />}
      <View style={{ flex: 1 }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 5 }}>
          <Text style={[ct.h3, loop && { fontSize: vfs(LOOP_ROW.name), flexShrink: 1 }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{c.title}{c.module === 'glow' ? <Text style={[ct.tiny, { color: CC.inkSoft }]}>{'  · from Glow'}</Text> : null}</Text>{c.group ? null : <Seals of={c.members[0]} side="hush" />}
          {c.pinned ? <Fx on={moPin} kind="pop" changesOnly trigger={c.pinned}><ChatIcon name="pin" size={13} color={CC.teal} /></Fx> : null}{c.locked ? <ChatIcon name="lock" size={13} color={CC.ink} /> : null}{c.muted ? <Ev motionKey="hush.r72_hush_chats_muted_icon_settle" kind="rise" trigger={c.muted}><Fx on={moMute} kind="pop" changesOnly trigger={c.muted}><ChatIcon name="mute" size={13} color={CC.inkSoft} /></Fx></Ev> : null}<Mo motionKey="hush.r72_hush_messages_disappearing_timer_icon" trigger={c.fadeSec ?? 0}>{c.fadeSec ? <ChatIcon name="fade" size={13} color={CC.aqua} /> : null}</Mo>
        </View>
        {draft ? <Mo motionKey="hush.r72_hush_chats_draft_label_fade"><Text style={[ct.tiny, { color: CC.coral }]}>{$t("app.chat.screens.Chats.draft", "Draft")}</Text></Mo> : null}
        <Text style={[ct.small, loop && { fontSize: vfs(LOOP_ROW.last) }, loop && fresh && { color: CC.ink, fontWeight: '600' }]} numberOfLines={loop ? 1 : look?.lines ?? 1}>{c.locked ? 'Locked chat' : c.request ? 'Message request · tap to review' : c.last ? <>{c.last.from === 'me' && c.last.kind !== 'system' ? 'You: ' : ''}<MoodLine s={lastSays} hushed={hushed} size={16} /></> : 'Say hi'}</Text>
      </View>
      <View style={[{ alignItems: 'flex-end', gap: S.xs }, look?.side]}>
        <Text style={[ct.small, { fontSize: vfs(loop ? LOOP_ROW.at : 11) }]}>{c.last ? when(c.last.at) : ''}</Text>
        {fresh ? <Fx on={moUnread} kind="pop" changesOnly trigger={c.unread} style={[s.unread, sky && !loop && { backgroundColor: sky.c.accent }]}><Text style={{ color: loop ? ON_SUN : sky ? sky.c.onAccent : inkOn(CC.teal), fontWeight: '700', fontSize: vfs(loop ? 13 : 11) }}>{c.unread || '•'}</Text></Fx> : null}
      </View>
    </>);
  return (
    <MoodRow><Ev motionKey="hush.r72_hush_chats_chat_moved_to_top" kind="slide" trigger={c.last?.at}>{sky ? <PressScale accessibilityRole="button" accessibilityLabel={said} onPress={onPress} onLongPress={onLong} delayLongPress={450} dim={moDim} scaleTo={0.99} accessibilityHint={picked !== undefined ? (picked ? $t('app.chat.screens.Chats.selected_tap_to_unselect', 'Selected. Tap to unselect') : $t('app.chat.screens.Chats.tap_to_select', 'Tap to select')) : onLong ? 'Hold for more choices' : undefined}
      style={{ flexDirection: 'row', alignItems: 'center', gap: loop ? LOOP_ROW.gap : lc ? LOOK.rowGap + 4 : sky.space.md, minHeight: loop ? LOOP_ROW.minHeight : lc ? LOOK.listRow + 4 : 64, paddingVertical: loop || lc ? vsp(LOOK.rowGap) : sky.space.md, borderTopWidth: first || loop ? 0 : StyleSheet.hairlineWidth, borderTopColor: sky.c.line }}>{body}</PressScale> : <CCard onPress={onPress} onLongPress={onLong} dim={moDim} hint={picked !== undefined ? (picked ? $t('app.chat.screens.Chats.selected_tap_to_unselect', 'Selected. Tap to unselect') : $t('app.chat.screens.Chats.tap_to_select', 'Tap to select')) : onLong ? 'Hold for more choices' : undefined} style={{ marginBottom: S.sm, padding: vsp(10), flexDirection: 'row', alignItems: 'center', gap: S.md, ...look?.card }}>{body}</CCard>}</Ev></MoodRow>
  );
}

function ChatRoomScreen({ navigation, route }: any) {
  const sendingNow = useRef(false);   // owner 15 Dec (real phone): a second tap or Enter while the first send is on its way sent the message twice
  const s = useStyles(make_s, 'chat.Chats.s');
  const selfieOn = useConfig(x => (x.cfg.features as any).reactionSelfie === true);
  const frankOn = useConfig(x => (x.cfg.features as any).messageFranking === true);   // L1531 proven reports (OFF)   // L1284 Reaction Selfie (OFF)
  const cards = { mysteryDrop: useConfig(x => (x.cfg.features as any).mysteryDrop !== false), togetherTimer: useConfig(x => (x.cfg.features as any).togetherTimer !== false), placeDrop: useConfig(x => (x.cfg.features as any).placeDrop !== false) };   // L1792: the admin's switches (ON by default, as released)
  const deepfakeOn = useConfig(x => (x.cfg.features as any).reportDeepfake === true);   // L1484 (OFF): a report reason for made-up media of a real person
  const shown = useShown();
  useScreenGuard('hush', true, route?.params?.id);   // R44 #3: Android blocks; iPhone detects and tells the chat (admin AND person on)
  const moKey = useMotion('hush.key_changed'); const [keyTurn, setKeyTurn] = useState(0);
  const moBlock = useMotion('hush.block_confirm'); const [shield, setShield] = useState(false);   // status only: a shield, no decoration
  // a web address may name the chat id convId or cid
  const id = route?.params?.id ?? route?.params?.convId ?? route?.params?.cid; const c = useChat(x => x.convs.find(v => v.id === id)); const kept = useChat(x => x.msgs[id]), olderLeft = useChat(x => x.older[id]), friends = useChat(x => x.friends); const outbox = useOutbox(s => s.items); const netOn = useOutbox(s => s.online);
  const msgs = [...(kept ?? []), ...chat.pendingFor(id)]; void outbox; const act = useRef({} as { sendMedia: (from: 'gallery' | 'camera', allow?: 'all' | 'images' | 'videos', cropFirst?: boolean, to?: Msg | null) => void; openSealedOnce: (m: Msg) => void });   // what a message row calls that reads the room as it is now (StillRow)
  const named = useGroupNames(c, c?.group ? msgs.map(m => m.from) : []); const nicks = useNicknames(id, c?.group ? [...new Set(msgs.map(m => m.from))].filter(x => x !== 'me') : [], c?.group);
  const trOn = useFeature('translation'); const setTr8 = useChatTranslate(s => s.set);
  useEffect(() => {      // this person's own "translate this chat": never for a chat locked with the PIN
    setTr8({ convId: id, target: null, locked: !!c?.locked }); if (!trOn || !id || c?.locked) return; let alive = true;
    call<{ auto: boolean; target: string | null }>('GET', `/conv/${encodeURIComponent(id)}/translate`).then(r => alive && setTr8({ convId: id, target: r.auto ? r.target : null, locked: false })).catch(() => {});
    return () => { alive = false; setTr8({ convId: null, target: null, locked: false }); }; }, [id, trOn, c?.locked]);      // eslint-disable-line react-hooks/exhaustive-deps

  // Group calls (features.groupCalls): show a "Join call" banner while a call is running in this group (polls every 15 s).
  const [gcall, setGcall] = useState<{ callId: string; participants: any[]; media: 'audio' | 'video' } | null>(null);
  useEffect(() => { if (!c?.group || !online()) return; let alive = true;
    const tick = () => call<any>('GET', `/calls/group/active?convId=${encodeURIComponent(id)}`).then(r => alive && setGcall(r.call ?? null)).catch(() => alive && setGcall(null));
    tick(); const t = setInterval(tick, 15000); const offs = ['left', 'ended', 'ring'].map(k => onEvent(`call.group.${k}`, tick)); return () => { alive = false; clearInterval(t); offs.forEach(f => f()); }; }, [id, c?.group]);
  const recentR = useRecentReactions(r => r.recent); const tipFor = useMemo(() => kept?.find(m => m.from !== 'me' && !m.deleted && scamTip(m.plain ?? m.text))?.id, [kept]); const [expSec, setExpSec] = useState(0); const [urgentNext, setUrgentNext] = useState(false); const [silentNext, setSilentNext] = useState(false); const silentOn = useConfig(x => { const f = x.cfg.features as any; const sec = ((c as any)?.module ?? 'hush') === 'hush' ? 'hush' : 'glow'; return f.silentMessages === true && f[`${sec}.silentMessages`] === true; });
  const myNewest = [...(kept ?? [])].reverse().find(m => m.from === 'me')?.id; useEffect(() => { setSilentNext(false); }, [myNewest]); /* a new message of mine (photo, voice, poll…) spends the silent choice; history loads don't */ /* audit-A H8 (OFF) */ const [txt, setTxt] = useState(''); const [reporting, setReporting] = useState<Msg | null>(null); const [remindFor, setRemindFor] = useState<Msg | null>(null); const remindOn = useConfig(x => (x.cfg as any).addons?.hush?.remindThem) !== false; const [reply, setReply] = useState<Msg | null>(null); const [sel, setSel] = useState<Msg | null>(null); const [editing, setEditing] = useState<Msg | null>(null);
  const [attach, setAttach] = useState(false); const typing = useTypingLook(), stickersOn = useStickersOn(), mojiFavsOn = useMojiFavsOn(); const [pickContact, setPickContact] = useState(false); const [pollQ, setPollQ] = useState(''); const [pollO, setPollO] = useState('Yes,No'); const [pollPics, setPollPics] = useState<Record<string, string>>({}); const listenOn = useSwitch('listenTogether'); const [songAsk, setSongAsk] = useState(false); const [quizRight, setQuizRight] = useState<string | null>(null); const [quizWhy, setQuizWhy] = useState(''); const pollPicsOn = useConfig(x => (x.cfg.features as any).chatPollPics === true); const [mode, setMode] = useState<'text' | 'viewonce' | 'later' | 'poll'>('text'); const [peek, setPeek] = useState<'once' | 'three' | 'hour'>('once');
  const [fx, setFx] = useState<EffectId | null>(null); const roomB = useRoomBubble(c?.roomMood); const moodRoom = useMoodSetOn('hush');      // LoopVib Chat (owner 26 Dec, OFF): the send effect chosen, my chat mood's bubbles
  const [unlocked, setUnlocked] = useState(false); const [lib, setLib] = useState<Msg | null>(null); const [showQuick, setShowQuick] = useState(false); const prefs = useChatPrefs(); const [tr, setTr] = useState<{ text: string; out: string | null } | null>(null);
  const tanglishOn = useConfig(x => x.cfg.features.tanglishTyping === true);   // O7 (OFF): Roman → தமிழ் suggestion, on the phone only
  const indicOn = useConfig(x => (x.cfg.features as any).indicTyping === true); const typingScript = useChatPrefs(x => x.typingScript) as Script | null | undefined; const picked = indicOn && !!typingScript && SCRIPTS.includes(typingScript);   // an old or broken value counts as none   // R162 (OFF): the script the person picked in Hush settings
  const hinglishOn = useConfig(x => x.cfg.features.hinglishTyping === true);   // R71 #71 (OFF): Roman → हिंदी suggestion, on the phone only
  const copyOn = useFlag('chatCopy'); const notesOn = useConfig(x => (x.cfg.features as any).myPlans === true); const chipsOn = useFlag('smartChips'); const slashOn = useFlag('slashCommands'); const polishOn = useFlag('quickPolish'); const phraseOn = useFlag('phrasebook');
  const simple = useSimple(); const [selMore, setSelMore] = useState(false); const micAt = useRef<number | null>(null); const held = useRef(false); const [hands, setHands] = useState(false); const [recSec, setRecSec] = useState(0);   // simple version: short hold menu, slide to cancel, tap-to-record
  const gridOn = useConfig(x => (x.cfg.features as any).trayGrid === true) || simple; const secCfg = useConfig(x => (x.cfg as any).sections);   // tray grid (owner approved 12 Dec), OFF = stacked
  const [trayPick, setTrayPick] = useState<string | null>(null); const [trayEdit, setTrayEdit] = useState(false); const [trayHidden, setTrayHidden] = useState<ReadonlySet<string>>(new Set());
  const trayAcct = useSession(x => x.activeId) ?? ''; useEffect(() => { let live = true; loadHidden(trayAcct).then(h => { if (live) setTrayHidden(h); }); return () => { live = false; }; }, [trayAcct]);
  const secOn = (k: string) => sectionOn(k, { grid: gridOn, picked: trayPick, hidden: trayHidden });
  useEffect(() => { if (id) prefs.toggleUnread(id, false); }, [id]); const [settings, setSettings] = useState(false); const night = useNight(); const [sheet, setSheet] = useState(false); const [fwd, setFwd] = useState<Msg | null>(null); const [hist, setHist] = useState<string | null>(null); const infoOn = useConfig(x => (x.cfg.features as any).messageInfo === true && x.cfg.features.readReceipts !== false); const [infoId, setInfoId] = useState<string | null>(null); const infoOf = infoId ? msgs.find(x => x.id === infoId && !x.deleted) : undefined; const histOf = hist ? msgs.find(x => x.id === hist) : undefined;
  const [compH, setCompH] = useState(0); useEffect(() => { useRoomFoot.setState({ foot: compH }); useSideFree.setState({ free: vsp(18) }); return () => { useRoomFoot.setState({ foot: 0 }); useSideFree.setState({ free: null }); }; }, [compH]); const { toast, show } = useCToast(compH || undefined); const scroll = useRef<any>(null); const ins = useSafeAreaInsets(); const insTop = ins.top + 8; const kbOpen = useKeyboardOpen(); const lockOn = useFeature('chatLock');   // owner 13 Dec: notices sit above the composer; RAJI's tab stands above the writing row and inside the bubbles' side strip, never on a time or tick
  const rt = useRealtime(s => s.status); const typers = useRealtime(s => s.typing[id]); const callsOn = useFlag('calls'); const billsOn = useSwitch('transactions'), photoCol = useSwitch('photoColours'); const sealedMediaOn = useFlag('e2eeMedia'); const groupCallsOn = useFlag('groupCalls'); const threadsOn = useConfig(x => (x.cfg.features as any).groupThreads === true); /* R164 (OFF) */ const voiceOn = useFlag('voiceNotes'); const snapsOn = useFlag('snaps'); const e2eeOn = useFlag('e2ee'); const mediaOn = useFlag('chatMedia'); const viewer = useMediaViewer();
  const skySt = useSkyline('hush'); const skyRoom = !!skySt; const leanRoom = [useFeature('lookCompact'), isSimple()].some(Boolean); const roomGlass = skySt?.glass ? skySt : null;   // Skyline: at 360 four round buttons squeezed the name, so search moves into the chat menu
  const callTypes = useDefaults()?.hush?.callTypes; const audioOk = !Array.isArray(callTypes) || callTypes.includes('audio'); const videoOk = !Array.isArray(callTypes) || callTypes.includes('video');
  const editMin = useLimit('editWindowMin', 15); const undoMin = useLimit('undoWindowMin', 60); const bigMax = useLimit('uploadMaxBytes', 0); const upMax = currentUploadMax(); const fileMax = useLimit('fileMaxMB', upMax / 1048576); const fileMB = bigMax > 0 ? upMax / 1048576 : Math.min(upMax / 1048576, fileMax);   // R96
  const noFwdOn = useConfig(x => (x.cfg.features as any).fileSharePermission === true); const [noFwd, setNoFwd] = useState(false);   // M52: the sender asks that a file isn't forwarded
  const multiOn = useConfig(x => (x.cfg.features as any).chatMultiSend === true); const multiCap = multiMax(useLimit('chatMultiSendMax', MULTI_DEFAULT_MAX)); const [original, setOriginal] = useState(false);   // L1203/L1204/L1208 several files at once, Original quality (OFF)
  const hp = useHushPrefs(s => s.prefs); const net = useNetInfo(); const [loadedMedia, setLoadedMedia] = useState<Record<string, boolean>>({});
  useEffect(() => { useHushPrefs.getState().load(); }, []);
  const heartOn = useConfig((x: any) => gestureOn(x.cfg.features.chatDoubleTap, true)) && hp.doubleTap !== false; const pullOn = useConfig((x: any) => gestureOn(x.cfg.features.chatPullReply, true)) && hp.pullReply !== false;   // owner, 15 Dec (both OFF)
  const taps = useRef(tapper()).current;
  const autoDl = net.type === 'cellular' ? hp.autoDownload.cellular : net.type === 'wifi' || net.type === 'ethernet' ? hp.autoDownload.wifi : hp.autoDownload.wifi && hp.autoDownload.cellular;
  const fs = Math.max(FONT_SCALE[hp.fontSize] ?? 1, appTextScale());   // Curated 041: the larger of the chat's and the app's text size
  const typingNow = Object.entries(typers ?? {}).some(([, t]) => t && Date.now() - t < 6000); void typingIn;
  const draftBack = useComposerDraft(id, txt, setTxt, !!editing);  // curated #003: unsent text survives leaving the chat (device only)
  const typingT = useRef<any>(null); const onType = (v: string) => { setTxt(v); if (!id) return; if (!typingT.current) chat.typing(id, true); clearTimeout(typingT.current); typingT.current = setTimeout(() => { chat.typing(id, false); typingT.current = null; }, 2500); };
  const mf = useMojiField(txt, onType);   // emoji keyboard (features.emojiKeyboard, OFF)
  const sky2 = useSky(c?.wallpaper);   // the living theme (OFF)
  const albumsOn = useConfig(x => (x.cfg.features as any)?.chatAlbums === true);   // M22 albums (OFF)
  const markupOn = useConfig(x => (x.cfg.features as any)?.chatMarkup === true);   // L1706 draw on a photo before sending (OFF)
  const magicOn = useConfig(x => (x.cfg.features as any)?.magicEdit === true) && mode !== 'viewonce';   // Magic Edit works on our server, so never for view-once or sealed photos
  const [markup, setMarkup] = useState<{ p: PickedPhoto; done: (p: PickedPhoto | null) => void } | null>(null);
  const trimOn = useConfig(x => (x.cfg.features as any)?.chatVideoTrim === true);   // CALLS_15DEC #13 trim a video before sending (OFF)
  const [trim, setTrim] = useState<{ v: PickedMedia; done: (v: PickedMedia | null) => void } | null>(null);
  // Owner 16 Dec, yes to the features page (all OFF): voice that plays once, a private answer to a group message, a scanned paper, a photo that moves
  const planA = useSwitch('chatPlan'), planB = useSwitch('rji'), planOn = planA && planB; const actsOn = useSwitch('chatActs'); const voiceOnceOn = useSwitch('voiceOnce'), privOn = useSwitch('replyPrivately'), paperOn = useSwitch('paperScan'); const [playOnce, setPlayOnce] = useState(false); const playOnceRef = useRef(false); playOnceRef.current = playOnce; const [scanOpen, setScanOpen] = useState(false);
  const [priv, setPriv] = useState<{ id: string; group: string; text: string } | null>(route?.params?.privately ?? null);
  const [moving, setMoving] = useState<{ f: PickedMedia; done: (x: PickedMedia | null) => void } | null>(null); const askMoving = (f: PickedMedia) => new Promise<PickedMedia | null>(res => setMoving({ f, done: x => { setMoving(null); res(x); } }));
  const askTrim = (v: PickedMedia) => new Promise<PickedMedia | null>(res => setTrim({ v, done: x => { setTrim(null); res(x); } }));
  const askMarkup = (p: PickedPhoto) => new Promise<PickedPhoto | null>(res => setMarkup({ p, done: x => { setMarkup(null); res(x); } }));
  const gamesOnNow = useConfig(x => gamesOn(x.cfg.features));   // R44 #8 (OFF)
  const chainOn = useConfig(x => (x.cfg.features as any)?.photoReplyChain === true);   // L1270 photo chain (OFF)
  const gifOn = useFlag('gifLibrary'); const [gifOpen, setGifOpen] = useState(false);
  const sealMediaRef = useRef(false);   // voice notes and papers can travel sealed too (e2eeMedia, OFF)
  const sendSealedFile = async (f: ToSeal) => { const r = await chat.sendEncryptedMedia(id, c!.members[0].id, '', [f], { replyTo: reply?.id }); if (r.keyChanged) { show(keyChangedWarning(c!.members[0].name), true); setKeyTurn(x => x + 1); } setReply(null); };
  const sealedRef = useRef(false);   // an encrypted chat: its voice notes are cleaned on the phone or not at all
  const voiceOk = useRef(false); const voiceEnds = useRef<any>(null); const voiceTold = useRef(false);   // in an encrypted chat the question comes before recording, so a No never costs a recording
  const voice = useVoiceRecorder(f => run(async () => { const uri = await cleanNote(f.uri, !!sealedRef.current);
    if (sealMediaRef.current) return sendSealedFile({ uri, name: `voice-${Date.now()}.m4a`, mime: 'audio/m4a', size: 0, kind: 'voice', durationSec: Math.max(1, f.durationSec), wave: f.wave });
    return chat.send(id, { text: `Voice note · ${f.durationSec}s`, kind: 'voice', durationSec: Math.max(1, f.durationSec), ...(playOnceRef.current && voiceOnceOn && !sealedRef.current ? { viewOnce: true } : {}) }, { uri, name: `voice-${Date.now()}.m4a`, mime: 'audio/m4a', size: 0 }, voiceTold.current).then(() => { setPlayOnce(false); show($t('app.chat.screens.Chats.voice_note_sent', 'Voice note sent')); }); }), m => show(m, true));
  useEffect(() => { if (!voice.on) { setHands(false); setRecSec(0); return; } const t = setInterval(() => setRecSec(n => n + 1), 1000); return () => clearInterval(t); }, [voice.on]);
  useEffect(() => { setSelMore(false); }, [sel?.id]);
  const [no, setNo] = useState<string | null>(null);      // why a chat that isn't on this phone yet can't be shown
  // Skyline check #6: never "Loading…" for ever when the chat list didn't load: say why
  const look = () => { if (!id) return; setNo(null); Promise.all([chat.ensure(), chat.openConv(id).then(() => chat.markRead(id))]).then(async () => { const has = () => useChat.getState().convs.some(v => v.id === id); if (!has()) await chat.refreshConvs();      // a new group opened from its notice, or made on another device: the list on this phone doesn't have it yet
    const x = useChat.getState(); if (has()) return; setNo(x.ready ? 'gone' : (x as any).error || 'Could not load this chat'); }).catch((e: any) => setNo(e?.message || 'Could not load')); };
  useEffect(() => { if (!id) chat.ensure(); watchConv(id, true); look(); const t = setInterval(() => { if (id && AppState.currentState !== 'background' && useRealtime.getState().status !== 'live') chat.openConv(id).then(() => chat.markRead(id)).catch(() => {}); }, 5000); return () => { clearInterval(t); watchConv(id, false); }; }, [id]);
  // Follow new messages only when the reader is at the bottom (or sent one); keep the place when older ones are added on top.
  const more = olderLeft ?? false; const [olderBusy, setOlderBusy] = useState(false); const [olderErr, setOlderErr] = useState(false);
  const pos = useRef({ y: 0, h: 0, view: 0, atEnd: true, hold: null as null | number, drag: false }).current;
  // P07: opened at one message (a decision), also when this chat was open underneath. Once per tap; only if it is in what is loaded, otherwise the chat stays as it was.
  // a call nobody answered: "Leave a voice message" or "Leave a video message" lands here and starts the chat's own recorder or camera, with all of this chat's rules
  const leaveDo = useRef<((w: 'voice' | 'video') => void) | null>(null); const leave = route?.params?.leave as 'voice' | 'video' | undefined;
  useEffect(() => { if (!leave || !c) return; const t = setTimeout(() => { navigation.setParams({ leave: undefined }); leaveDo.current?.(leave); }, 700); return () => clearTimeout(t); }, [leave, !!c]);
  const goTo = useRef<string | null>(null); const tapSeen = useRef(0); const tap = Number(route?.params?.tap ?? 0); const moFound = useMotion('hush.r72_hush_chats_jump_to_message_scroll');   // the found message: scrolled to smoothly and tinted once (Reduce Motion: a jump, no tint)
  if (tap && tap !== tapSeen.current && msgs.length) { tapSeen.current = tap; if (msgs.some(m => m.id === route.params.at)) { goTo.current = route.params.at; pos.atEnd = false; } }
  // Jump to the newest message: shown once the reader is more than a screen above the end (state changes only when it flips)
  const mentionOn = useConfig(x => (x.cfg.features as any).mentionJump === true); const myHandle = useChat(x => x.profile?.handle); const [mentionAt, setMentionAt] = useState<string | null>(null);   // R72: jump to a message that names me (OFF)
  const growOn = useMotion('hush.r72_hush_messages_composer_grow_smooth'); const boxH = useRef(0);   // R72 (OFF, and still under Reduce Motion): the box grows a line at a time
  const layoutV2 = useConfig(x => (x.cfg.features as any).chatLayoutV2 === true) || loopWorn(); const dateChipsOn = useConfig(x => (x.cfg.features as any).chatDateChips === true) || layoutV2; const lineOn = useConfig(x => (x.cfg.features as any).chatUnreadDivider === true);   // R72 (OFF)
  const unreadLine = useRef<string | null | undefined>(undefined); if (unreadLine.current === undefined && msgs.length) unreadLine.current = firstUnread(msgs, c?.unread ?? 0);   // fixed when the chat opens
  useFxOpen(id, msgs, unreadLine.current); const fxAgain = useFxAgain();      // send effects (OFF): what came while open, or the newest unread one, plays once; "Play the effect again"
  const keepOn = useConfig(x => (x.cfg.features as any).chatKeepMsg === true), avStickersOn = useConfig(x => (x.cfg.features as any).avatarStickers === true);   // owner 15 Dec (OFF)
  const goDay = async (date: string) => {   // chatGoToDate: the first message of that day; older pages are read until it is here
    try {
      const r = await call<{ id: string | null; at: number; sameDay: boolean }>('GET', `/conv/${id}/day?date=${date}&tz=${-new Date(`${date}T12:00:00`).getTimezoneOffset()}`);
      if (!r.id) return show($t("app.chat.screens.Chats.no_msgs_after", "There are no messages on or after that day"));
      const here = () => (useChat.getState().msgs[id] ?? []).some(m => m.id === r.id);
      for (let n = 0; n < 60 && !here() && useChat.getState().older[id]; n++) await chat.loadOlder(id);
      if (!here()) return show($t("app.chat.screens.Chats.day_too_far", "That day is too far back to open here"), true);
      if (!r.sameDay) show($t("app.chat.screens.Chats.next_day", "Nothing on that day. Showing the next message."));
      showSettings(false); navigation.setParams({ at: r.id, tap: Date.now() });
    } catch (e: any) { show(e.message, true); }
  };
  const [jump, setJump] = useState(false); const moJump = useMotion('hush.scroll_to_bottom'); const moTyping = useMotion('hush.typing'); const last = msgs[msgs.length - 1];
  useEffect(() => { if (last?.from === 'me' && !goTo.current) pos.atEnd = true; if (!pos.atEnd || settings) return; const t = setTimeout(() => scroll.current?.scrollToEnd({ animated: false }), 50); return () => clearTimeout(t); }, [last?.id]);
  const firstId = msgs[0]?.id; const prevIds = useRef<string[]>([]);
  useLayoutEffect(() => { const was = prevIds.current; prevIds.current = msgs.map(m => m.id); if (was.length && was[0] !== firstId && !pos.atEnd && (msgs.some(m => m.id === was[0]) || was.includes(firstId))) pos.hold = pos.h; });   // rows added, or expired, above the reader
  const loadOlder = () => { if (olderBusy || !more) return; setOlderBusy(true); setOlderErr(false); pos.atEnd = false; chat.loadOlder(id).catch(() => setOlderErr(true)).finally(() => setOlderBusy(false)); };
  const pull = () => { if (more) return loadOlder(); setOlderBusy(true); setOlderErr(false); chat.resync(id).then(() => chat.markRead(id)).catch(() => setOlderErr(true)).finally(() => setOlderBusy(false)); };
  // A long chat: the newest messages are drawn first, the older ones after them in steps, so the page answers a touch in between; far off the screen a message keeps only its height (FarRow). On the web, and for a screen reader, all are drawn.
  const { width, height } = useWindowDimensions(); const [near] = useState(() => nearScreen(height)); const [many, setMany] = useState(FIRST_ROWS); const [readAll, setReadAll] = useState(Platform.OS === 'web');
  const inAll = many >= msgs.length && !!kept; useEffect(() => { if (many === Infinity || !kept) return; const t = setTimeout(() => { if (!pos.atEnd) pos.hold = pos.h; setMany(inAll ? Infinity : many + FIRST_ROWS); }, many === FIRST_ROWS ? 350 : 60); return () => clearTimeout(t); }, [many, inAll, !kept]);
  useEffect(() => { AccessibilityInfo.isScreenReaderEnabled().then(on => setReadAll(r => r || on)).catch(() => {}); const a = AccessibilityInfo.addEventListener('screenReaderChanged', on => setReadAll(Platform.OS === 'web' || on)); return () => a?.remove(); }, []);
  const onScroll = (e: any) => { const n = e.nativeEvent; pos.y = n.contentOffset.y; pos.view = n.layoutMeasurement.height; near.scroll(pos.y, pos.view); if (mentionOn) { const at = mentionAbove(msgs, near.boxes, pos.y, myHandle); setMentionAt(x => (x === at ? x : at)); } pos.atEnd = n.contentSize.height - pos.y - pos.view < 120; const far = n.contentSize.height - pos.y - pos.view > pos.view; setJump(j => (j === far ? j : far)); if (pos.drag && pos.y < 80) { pos.drag = false; loadOlder(); } };
  // The settings card is the first thing in the list: the list goes up to it, and back down to the newest message when it closes.
  const showSettings = (on: boolean) => { Keyboard.dismiss(); pos.hold = null; pos.atEnd = !on; setSettings(on); setTimeout(() => (on ? scroll.current?.scrollTo({ y: 0, animated: false }) : scroll.current?.scrollToEnd({ animated: false })), 60); };
  const pick = (m: any) => { Keyboard.dismiss(); setSel(m); };   // the menu sits at the bottom of the page: with the keyboard up it opened behind it
  const toEnd = () => { scroll.current?.scrollToEnd({ animated: false }); setTimeout(() => { if (pos.atEnd) scroll.current?.scrollToEnd({ animated: false }); }, 80); };   // Android: the first one still uses the old height
  const [placed, setPlaced] = useState(false); useEffect(() => { if (placed || !kept) return; const t = setTimeout(() => setPlaced(true), 260); return () => clearTimeout(t); }, [placed, !kept]);   // the messages are shown once the newest one stands in its place: they were seen from the top first, then jumped
  const onSize = (_: number, h: number) => { if (HOLDS_ITSELF) pos.hold = null; if (pos.hold != null) { const y = keepPlace(pos.y, pos.hold, h); pos.hold = null; scroll.current?.scrollTo({ y, animated: false }); } else if (pos.atEnd && !settings) toEnd(); pos.h = h; };
  const onView = () => { if (pos.atEnd && !settings && pos.hold == null && !goTo.current) toEnd(); };   // the keyboard made the list shorter: the newest message stays in sight
  const myKey = useMyKey(!!e2eeOn);
  // R23 Sealed v3 (Megolm, audited engine): admin `sealed` (+ `sealedGroups` for groups), a sealed conversation, and an engine that runs here.
  const onceOn = useConfig(x => (x.cfg.features as any).sealedViewOnce === true); const [onceView, setOnceView] = useState<{ m: Msg; text: string; media: SealedFile[] } | null>(null);
  const laterOn = useFeature('sendLater');   // OFF: no Send later chip (the server refuses it then)
  const viewOnceOn = useFeature('viewOnce');   // OFF: no View once chip, and the server refuses it
  useEffect(() => { if ((!viewOnceOn || c?.noViewOnce) && mode === 'viewonce') setMode('text'); }, [viewOnceOn, mode, c?.noViewOnce]);   // turned off while it was picked: back to a plain send
  useEffect(() => { if (!laterOn && mode === 'later') setMode('text'); }, [laterOn, mode]);   // turned off while it was picked: back to a plain send (bg vibeloop8)
  const ownRoom = useOwn();   // LoopVib names and places (OFF)
  const sendPlace = async () => { setAttach(false); try { const p = await askPlace(Location); if (!p.granted) return show($t('app.chat.screens.Chats.location_is_off', 'Location is off'), true); show($t('app.chat.screens.Chats.finding_place', 'Finding your place…')); const at = await placeNow(Location as any); if (!at) return show($t('app.chat.screens.Chats.no_place', 'Your place could not be found. Try again near a window or outside.'), true); await sendCard(tok.place(at.lat, at.lng, at.name)); } catch (e: any) { show(e.message, true); } };
  const wayOn = useConfig(x => (x.cfg.features as any).placeWay === true); const [wayAsk, setWayAsk] = useState(false); const thingsOn = useThings(), billOn = useConfig(x => (x.cfg.features as any).transactions === true && (x.cfg.features as any).billSend === true); const [thingAsk, setThingAsk] = useState(false);
  const boardOn = useBoardOn(); const upiOn = useConfig(x => (x.cfg.features as any).chatUpi === true); const [upiAsk, setUpiAsk] = useState(false), [tableOpen, setTableOpen] = useState(false); const [liveAsk, setLiveAsk] = useState(false); const liveHere = useLiveHere(!!c?.group); const roundOn = useConfig(x => (x.cfg.features as any).roundVideo === true) && Platform.OS !== 'web', roundMax = useLimit('roundVideoMaxSec', 60);
  const sealedOn = useConfig(x => x.cfg.features.sealed === true); const sealedGroupsOn = useConfig(x => (x.cfg.features as any).sealedGroups === true);
  const appOnly = useConfig(x => (x.cfg.features as any).webSealOpenApp === true); const webKeys = useWebKeys(appOnly);
  const v3 = !!(sealedOn && c?.e2ee && (!c?.group || sealedGroupsOn) && sealedSupported());
  const [v3Ready, setV3Ready] = useState(false); const [newDevs, setNewDevs] = useState<PendingDevice[]>([]);
  useEffect(() => { if (!v3) return; const at = scope(), me = useSession.getState().activeId ?? '', tok = useSession.getState().token ?? '';
    (sealedReadyFor(me) ? Promise.resolve(true) : startSealed(me, tok)).then(ok => { setV3Ready(!!ok); if (ok && same(at)) chat.openSealed(id); }).catch(() => setV3Ready(false)); }, [v3]);
  // R23 step 4: in a sealed group, every member device change since this phone last looked becomes a visible line (never silent).
  const [devLines, setDevLines] = useState<string[]>([]);
  useEffect(() => { if (!v3 || !v3Ready || !c?.group) { setDevLines([]); return; } let live = true; const me = useSession.getState().activeId ?? ''; const key = `vl-sealed-devs-${me}-${id}`;
    allMembers(c).then(all => deviceSnapshot(all.map(m => m.id).filter(x => x !== me)).then(async now => { const before = JSON.parse((await AsyncStorage.getItem(key).catch(() => null)) ?? '{}');
      const lines = groupDeviceLines(before, now, uid => all.find(m => m.id === uid)?.name ?? $t('app.chat.screens.Chats.someone', 'Someone')); if (!live) return;
      if (lines.length) setDevLines(x => [...x, ...lines].slice(-5)); await AsyncStorage.setItem(key, JSON.stringify(now)).catch(() => {}); })).catch(() => {});
    return () => { live = false; }; }, [v3, v3Ready, c?.group, c?.memberCount ?? c?.members.length, msgs.length]);
  const vaultHere = useVaultIds(); const quietKeys = quietKeyboard(useConfig(x => (x.cfg.features as any).quietKeyboard === true), vaultHere.includes(c?.id ?? ''));   // H14
  const hushed = useCovered(); useElderVoice(id, hushed); useEffect(() => { if (hushed) Speech.stop(); }, [hushed]); useEffect(() => () => { Speech.stop(); }, []);   // reading aloud ends with the chat, and when the vault locks
  useGivenFiles(c && !(c.locked && lockOn && !unlocked) ? c.title : null, () => act.current.sendMedia?.('gallery'));      // a computer: a photo dropped here or pasted (webDragDrop, OFF)
  const hadIt = useRef(false); if (c) hadIt.current = true;   // the chat went away while open (a block): say so, never spin
  const menuList = useFeature('chatMenuList'), rajiAsk = [useFeature('chatAskRaji'), useFeature('rji'), useFeature('raji01')].every(Boolean); const listTop = useRef(0);      // owner 27 Dec (both OFF)
  const rajiMine = useRajiMine(rajiAsk);
  if (!c) return <CScreen><CHeader title={$t("app.chat.screens.Chats.hush", "Hush")} /><Text style={ct.small}>{hadIt.current ? 'This chat is closed.' : no === 'gone' ? $t("app.chat.screens.Chats.not_here", "This chat isn't in your list any more.") : no ?? $t("app.chat.screens.Chats.loading", "Loading…")}</Text>{no && no !== 'gone' && !hadIt.current ? <CBtn small kind="ghost" title={$t("app.components.UI.try_again", "Try again")} onPress={look} /> : null}</CScreen>;
  if (c.locked && lockOn && !unlocked) return <LockGate onOpen={() => setUnlocked(true)} title={c.title} />;
  const tk = c.theme ?? hp.bubbleTheme; const plain = !tk || tk === 'aqua'; const theme0 = plain && (night || loopWorn()) ? (loopWorn() ? [nightInk().violet, nightInk().violet] : [nightInk().violet2, nightInk().deep]) as [string, string] : BUBBLE_THEMES[tk] ?? (photoCol ? readBubble(tk) : null) ?? BUBBLE_THEMES.aqua; const theme = roomB ?? theme0;   // approved look: violet by default, the filled blue in the LoopVib look; chatRoomMood (OFF): my chat mood colours my bubbles here
  const run = async (fn: () => Promise<any>, ok?: string) => { try { await fn(); if (ok) show(ok); } catch (e: any) { show(e.message, true); } };
  // Sealed chat: every plain text send (replies, scheduled, slash results) goes through E2EE — never silently as plaintext.
  const sealed = !!(e2eeOn && c.e2ee && !c.group) || v3;
  const lastOrder: Record<string, string> = {}; for (const m of msgs) { const o = (m.ref as any)?.order?.id; if (o) lastOrder[o] = m.id; }      // an order's steps sit under its newest message
  const toApp = openInApp({ web: Platform.OS === 'web', on: appOnly, sealed, keeps: webKeys });   // this browser can't keep the key: the app instead of the composer
  const once = viewOnceChoice({ sealed, group: !!c.group, on: onceOn });   // hidden: no view-once button in this encrypted chat, and a line says why
  const said = { on: !!e2eeOn, group: !!c.group, server: c.e2ee === true, key: myKey };   // words only; never decides how a message is sent
  const sealMedia = sealedMediaOn && !v3 && !!(e2eeOn && c.e2ee && !c.group);   // photos/videos encrypted on this phone (OFF)
  // Sealed on: a photo, a file or a voice note is refused. Said BEFORE the camera, the gallery or the recorder opens (it was said only at Send, after the photo was taken and edited), and the rows that can only refuse are not offered.
  const sealedWhy = $t("app.chat.screens.Chats.sealed_is_on_only_text_is_sealed_for_now", "Sealed is on: only text is sealed for now, so files, photos, voice notes, polls and cards won't send, and messages can't be planned for later."); const filesShut = !!shutBefore(c, 'photo'), mediaShut = !sealMedia && filesShut, laterShut = !!shutBefore(c, 'scheduled'); const shutNow = (shut: boolean) => { if (shut) throw new Error(sealedWhy); };
  const onceNoMedia = onceMediaHidden({ viewOnce: mode === 'viewonce', once, sealedMedia: sealMedia });   // v3 Sealed: view-once is words only
  const sendText = async (text: string, meta: { replyTo?: string; sendAt?: number; viewOnce?: boolean; effect?: string } = {}) => {
    if (!sealed) { const u = urgentNext; const q = silentOn && silentNext && !u; setUrgentNext(false); setSilentNext(false); return chat.send(id, { text, ...meta, ...(expSec ? { expireAfterSec: expSec } : {}), ...(u ? { urgent: true } : {}), ...(q ? { silent: true } : {}) }); }
    if (v3) { if (!v3Ready) throw new Error('Secure chat is still starting on this device — try again in a moment');
      try { await chat.sendOrKeep(id, text, meta, () => chat.sendSealed(id, text, meta)); setNewDevs([]); } catch (e) { if (e instanceof NewDeviceError) { setNewDevs(e.devices); throw new Error(e.message); } throw e; }
      return; }
    const r = await chat.sendOrKeep(id, text, meta, () => chat.sendEncrypted(id, c.members[0].id, text, meta));
    if (r.keyChanged) show(keyChangedWarning(c.members[0].name), true);
    if (r.keyChanged) setKeyTurn(x => x + 1);   // motion: the key icon turns
  };
  // Buttons that send a card, a sticker or a ready-made reply: encrypted in an encrypted chat, exactly as before in any other.
  // features.sealedViewOnce: the files are opened on this phone first (the ack deletes the server copy), then the ack, then it is shown once.
  const openSealedOnce = (m: Msg) => run(async () => {
    if (!canShowOnce(m)) throw new Error($t('app.chat.screens.Chats.once_cant_open', 'This view-once message can’t be opened on this phone.'));
    const media = m.media ?? []; const { openSealed } = await import('../sealMedia');
    if ((await Promise.all(media.map(openSealed))).some(u => !u)) throw new Error($t('app.chat.screens.Chats.once_cant_open', 'This view-once message can’t be opened on this phone.'));
    await chat.ackSealedOnce(id, m.id); setOnceView({ m, text: m.plain ?? '', media });
  });
  const closeOnce = () => { const v = onceView; setOnceView(null); if (v?.media.length) import('../sealMedia').then(x => x.forgetOpened(v.media)).catch(() => {}); };
  const sendCard = (text: string): Promise<any> => (sealed ? sendText(text) : chat.send(id, { text }));
  const send = () => { if (sendingNow.current) return; sendingNow.current = true; buzz(); return run(async () => { const words = mode === 'poll' ? txt : await guardWords(txt); if (words !== null) await sendOnce(words); }).finally(() => { sendingNow.current = false; }); };      // privateGuard (OFF): a card or Aadhaar number or a code is asked about first
  const sendOnce = async (txt: string) => {
    if (slashOn && txt.trim().startsWith('/')) { const r = runSlash(txt, 'I'); if (!r) throw new Error('Unknown or incomplete command'); if (r.kind === 'poll') { await chat.send(id, { text: r.q, kind: 'poll', poll: { q: r.q, options: r.options } }); if (sealed) show($t('app.chat.screens.Chats.poll_sent_polls_are_not_end_to', 'Poll sent · polls are not end-to-end encrypted')); } else await sendText(r.text, { sendAt: r.sendAt }); setTxt(''); return; }
    if (editing) { await chat.edit(id, editing.id, txt); setEditing(null); setTxt(''); return; }
    if (mode === 'poll') { const opts = pollO.split(',').map(x => x.trim()).filter(Boolean); if (!pollQ.trim() || opts.length < 2) throw new Error('A poll needs a question and 2+ options'); await chat.send(id, { text: pollQ, kind: 'poll', poll: { q: pollQ, options: opts, ...(pollPicsOn && picsFor(opts, pollPics) ? { pics: picsFor(opts, pollPics) } : {}), ...quizBody(opts, quizRight, quizWhy) } }); setPollPics({}); setQuizRight(null); setQuizWhy(''); setPollQ(''); setMode('text'); return; }
    if (!txt.trim()) return;
    if (planOn && c?.group && planLine(txt)) { await call('POST', `/conv/${id}/plan`, { text: txt.trim().slice(0, 300) }); setTxt(''); navigation.navigate('GroupPlan', { convId: id }); return; }      // ideas26 #4: the one line goes to RAJI, not into the chat
    if (mode === 'viewonce' && once === 'hidden') { setMode('text'); throw new Error($t('app.chat.screens.Chats.once_not_here', 'View-once isn’t available in this encrypted chat yet. Your text is still here: send it as a normal message.')); }
    if (mode === 'viewonce' && once === 'sealed') await sendText(txt.trim(), { replyTo: reply?.id, viewOnce: true });
    else if (mode === 'viewonce') await chat.send(id, { text: txt.trim(), replyTo: reply?.id, viewOnce: true, ...(peek === 'three' ? { viewLimit: 3 } : peek === 'hour' ? { viewForSec: 3600 } : {}) } as any);
    else if (priv && privOn) { const mine = txt.trim(); if (sealed) await sendText(`${$t('app.chat.screens.Chats.from_group', 'From {group}').replace('{group}', priv.group)}: “${priv.text.slice(0, 200)}”\n${mine}`); else await chat.send(id, { text: mine, privateReplyTo: priv.id } as any); setPriv(null); }   // encrypted: their words go inside the message, our server is not told
    else { const said = txt.trim(), was = reply; if (mode === 'text') { setTxt(''); setReply(null); }   // owner 22 Dec: the box clears at once; a failed send puts the words back
      try { await sendText(said, { replyTo: was?.id, sendAt: mode === 'later' ? Date.now() + 3600_000 : undefined, ...(fx && !sealed ? { effect: fx } : {}) }); } catch (e) { if (mode === 'text') { setTxt(t => t || said); setReply(r => r ?? was); } throw e; } }
    setTxt(''); setReply(null); setFx(null); if (mode !== 'text') { show(mode === 'later' ? $t('app.chat.screens.Chats.scheduled_for_1_hour_from_now', 'Scheduled for 1 hour from now') : $t('app.chat.screens.Chats.sent_as_view_once', 'Sent as view-once')); setMode('text'); }
  };
  /** L1284: answer one message with a selfie from the front camera: a photo reply the app shows round. */
  const sendSelfie = (to: string) => run(async () => { shutNow(filesShut);
    const list = await pickMany('camera', { allow: 'images', max: 1, front: true }); if (!list.length) return;
    await mayGoPlain(c, 'photo');
    if (!(await okToUploadNow(list[0].size ?? 0, 'hush'))) return;
    await chat.send(id, { text: '', kind: 'file', replyTo: to, selfie: true }, { uri: list[0].uri, name: list[0].name, mime: list[0].mime, size: list[0].size }, true);
    show(netOn ? $t("app.chat.screens.Chats.selfie_sending", "Selfie sending") : $t("app.chat.screens.Chats.selfie_offline", "Saved offline. It sends when you reconnect"));
  });
  /** Round video message (roundVideo, OFF): the front camera, then straight to the chat. */
  const sendRound = () => run(async () => { shutNow(filesShut);
    const list = await pickMany('camera', { allow: 'videos', max: 1, front: true, maxVideoSec: roundMax }); if (!list.length) return;
    await mayGoPlain(c, 'photo');
    if (!(await okToUploadNow(list[0].size ?? 0, 'hush'))) return;
    await chat.send(id, { text: '', kind: 'file', replyTo: reply?.id, round: true }, { uri: list[0].uri, name: list[0].name, mime: list[0].mime, size: list[0].size }, true); setReply(null);
  });
  const rajiFor = (m: Msg) => { const v = vaultNow(); return rajiAsk && rajiMine && !keptPrivate(c) && mayCopyOrForward(m) && !parseToken(m.text) && !parseSticker(m.text) && !parseCustom(m.text) ? rajiMay(m as any, c as any, v.on && (!v.ready || v.ids.includes(id))) : null; };
  const ext = !simple || selMore;      // the hold menu: everything, or the everyday choices and a "More" button
  const canVoice = !txt.trim() && mode !== 'poll' && voiceOn && Platform.OS !== 'web';
  // held: the finger is up by the time an encrypted chat has asked, so it says "hold again"; tapped (simple version): it can start at once
  sealedRef.current = !!sealed; sealMediaRef.current = sealMedia;
  const record = (tapped = false) => { if (!sealMedia && shutBefore(c, 'voice')) return show(sealedWhy, true); if (!sealed || sealMedia || voiceOk.current) { voiceTold.current = voiceOk.current; voiceOk.current = false; return voice.start(); } run(async () => { await mayGoPlain(c, 'voice');
    if (tapped) { voiceTold.current = true; return voice.start(); }
    voiceOk.current = true; clearTimeout(voiceEnds.current); voiceEnds.current = setTimeout(() => { voiceOk.current = false; }, 60_000); show($t('app.chat.screens.Chats.hold_again_to_record', 'Hold again to record')); }); };
  leaveDo.current = w => { if (w === 'video') return sendMedia('camera', 'videos'); if (!canVoice) return show($t('app.chat.screens.Chats.voice_phone', 'Voice notes can be recorded in the LoopVib app on your phone.')); setHands(true); record(true); };
  const sendMedia = (source: 'gallery' | 'camera', allow: 'all' | 'images' | 'videos' = 'all', cropFirst = false, to: Msg | null = reply) => {   // to: named by the button that also sets it (a photo chain), because `reply` here is still the old one
    setAttach(false); run(async () => { shutNow(mediaShut);
    const words = (await guardWords(txt))?.trim(); if (words === undefined) return;
    if (onceNoMedia) throw new Error($t('app.chat.screens.Chats.once_words_only', 'In this Sealed chat, view-once is for words only, so photos and videos are hidden.'));
    // V7 media: pick up to 10 photos/videos at once; each is its own message (caption on the first), uploads queue in order
    const many = multiOn && !sealMedia && source === 'gallery' && !cropFirst;
    const list = await pickMany(source, cropFirst ? { allow: 'images', max: 1, aspect: [4, 3], original: multiOn && original } : { allow, max: source === 'gallery' ? (many ? multiCap : 10) : 1, original: multiOn && original }); if (!list.length) return;  // curated #075: crop/rotate in the system editor first
    if ((markupOn || magicOn) && !sealMedia && list.length === 1 && /^image\//.test(list[0].mime)) { const m = await askMarkup(list[0]); if (!m) return; list[0] = { ...list[0], ...m }; }   // L1706 (OFF)
    if (trimOn && !sealMedia && list.length === 1 && list[0].kind === 'video' && (list[0].durationSec ?? 0) > 1) { const v = await askTrim(list[0]); if (!v) return; list[0] = v; }   // CALLS_15DEC #13 (OFF)
    if (sealMedia) {   // encrypted on this phone: cleaned, sealed, uploaded, then one encrypted message carries the keys
      if (!(await okToUploadNow(list.reduce((n, f) => n + (f.size ?? 0), 0), 'hush'))) return;
      show(list.length === 1 ? (list[0].kind === 'video' ? $t('app.chat.screens.Chats.encrypting_the_video', 'Encrypting the video…') : $t('app.chat.screens.Chats.encrypting_the_photo', 'Encrypting the photo…')) : `Encrypting ${list.length} items…`);
      const asOnce = mode === 'viewonce' && once === 'sealed'; const r = await chat.sendEncryptedMedia(id, c.members[0].id, words, list, { replyTo: to?.id, ...(asOnce ? { viewOnce: true } : {}) }); if (asOnce) setMode('text');
      if (r.keyChanged) { show(keyChangedWarning(c.members[0].name), true); setKeyTurn(x => x + 1); }
      setTxt(''); setReply(null); return;
    }
    await mayGoPlain(c, 'photo');   // one question for the whole pick
    if (list.length === 1 && list[0].film) { const m = await askMoving(list[0]); if (!m) return;
      if (m.moving) { if (!(await okToUploadNow(m.size ?? 0, 'hush'))) return; show($t('app.chat.screens.Chats.moving_up', 'Sending the moving photo…')); const up = await uploadPicked(m); await chat.send(id, { text: words, kind: 'file', replyTo: to?.id, ...(expSec ? { expireAfterSec: expSec } : {}), attachment: { url: up.url, name: m.name, mime: m.mime } } as any, undefined, true); setTxt(''); setReply(null); return; } }
    if (!(await okToUploadNow(list.reduce((n, f) => n + (f.size ?? 0), 0), 'hush'))) return;   // big, and on mobile data
    if (many && list.length > 1) { await sendMany(list, words, to); return; }
    for (let i = 0; i < list.length; i++) { const f = list[i]; await chat.send(id, { text: i === 0 ? words : '', kind: 'file', replyTo: i === 0 ? to?.id : undefined, ...(expSec ? { expireAfterSec: expSec } : {}), ...((f as any).coverUrl ? { attachmentPoster: (f as any).coverUrl } : {}) }, { uri: f.uri, name: f.name, mime: f.mime, size: f.size }, true); }
    const one = list.length === 1 ? (list[0].kind === 'video' ? 'Video' : 'Photo') : `${list.length} items`;
    setTxt(''); setReply(null); show(netOn ? `${one} uploading — keep chatting` : 'Saved offline — sends when you reconnect');
  }); };
  const sendMany = async (list: { uri: string; name: string; mime: string; size?: number }[], words: string, to: Msg | null = reply) => {
    show($t("app.chat.screens.Chats.multi_sending", "Sending {n} files…").replace('{n}', String(list.length)));
    const album = albumsOn && list.length >= 2 && list.every(f => /^(image|video)\//.test(f.mime));
    await chat.sendBatch(id, list.map(f => ({ uri: f.uri, name: f.name, mime: f.mime, size: f.size ?? 0 })), { text: words, replyTo: to?.id, expireAfterSec: expSec || undefined, album, noForward: noFwdOn && noFwd });
    setTxt(''); setReply(null); show($t("app.chat.screens.Chats.multi_sent", "{n} files sent").replace('{n}', String(list.length)));
  };
  const pickFiles = () => { setAttach(false); run(async () => { shutNow(filesShut);
    const words = (await guardWords(txt))?.trim(); if (words === undefined) return;
    const r = await (opening(), DocumentPicker).getDocumentAsync({ copyToCacheDirectory: true, multiple: true, type: '*/*' }); const list = !r.canceled ? r.assets : []; if (!list.length) return;
    if (list.length > multiCap) throw new Error($t("app.chat.screens.Chats.multi_too_many", "Up to {n} files at once").replace('{n}', String(multiCap)));
    for (const a of list) { const no = pickProblem(a.name); if (no) throw new Error(no); if ((a.size ?? 0) > fileMB * 1048576) throw new Error(`Files can be up to ${fileMB} MB`); }
    await mayGoPlain(c, 'photo');
    if (!(await okToUploadNow(list.reduce((n, a) => n + (a.size ?? 0), 0), 'hush'))) return;
    await sendMany(list.map(a => ({ uri: a.uri, name: a.name, mime: a.mimeType ?? 'application/octet-stream', size: a.size ?? 0 })), words);
  }); };
  const nameOf = (from: string) => (from === 'me' ? 'You' : named(from) ?? $t('app.chat.screens.Chats.member', 'Member'));
  // Everything a message row is drawn from. What is new in the row's drawing below must be in here too, or the row stays as it was.
  act.current = { sendMedia, openSealedOnce };
  const roomLook = [id, width, fs, autoDl, heartOn, albumsOn, layoutV2, dateChipsOn, lineOn, simple || pullOn, !!toApp, readAll, actsOn, chainOn, billsOn, moFound, theme.join(), c.group, c.title, dayText(Date.now())].join('|');
  const rowOn = (m: Msg, i: number, l: Msg[]): unknown[] => [m, roomLook, c.members, c.vanish, sky2, tap && m.id === route.params?.at ? tap : 0, m.id === goTo.current, m.id === unreadLine.current, m.id === tipFor, sel?.id === m.id, !!loadedMedia[m.id], actsOn && i >= l.length - 60,
    dateChipsOn && chipAbove(m.at, l[i - 1]?.at), layoutV2 ? runOf(l, i) : '', c.group && m.from !== 'me' ? `${nameOf(m.from)}|${nicks[m.from] ?? ''}|${layoutV2 && sameDaySender(l[i - 1], m)}` : '', c.moodBubbles?.[m.from], !!m.ref && lastOrder[(m.ref as any).order?.id] === m.id, ...(albumsOn && m.ref?.type === 'album' ? albumRun(l, i) : [])];
  return (
    // Android draws edge-to-edge, so the window no longer shrinks for the keyboard: the composer is pushed up by padding instead.
    <KeyboardAvoidingView behavior="padding" style={{ flex: 1, backgroundColor: roomGlass ? roomGlass.c.bg : CC.bg }}>
      <VideoTrimSheet video={trim?.v ?? null} onDone={v => trim?.done(v)} />
      <MovingAsk file={moving?.f ?? null} onDone={f => moving?.done(f)} />
      {paperOn ? <PaperScan open={scanOpen} onClose={() => setScanOpen(false)} onSend={f => chat.send(id, { text: '', kind: 'file', replyTo: reply?.id, ...(expSec ? { expireAfterSec: expSec } : {}), attachment: f } as any).then(() => setReply(null))} /> : null}
      <MarkupSheet draw={markupOn} magic={magicOn} photo={markup?.p ?? null} onDone={p => markup?.done(p)} />
      {roomGlass && !c.wallpaper && !c.wallpaperUrl ? <SkyGlassGround glass={roomGlass.glass!} base={roomGlass.c.bg} /> : null}{/* R190 Skyline glass: the glows behind the room, unless the chat has its own wallpaper */}
      <View style={{ paddingTop: insTop, paddingHorizontal: vsp(18), backgroundColor: roomGlass ? 'transparent' : CC.bg }}>
          <CHeader title={c.title} face={c.group ? <View style={{ width: 42, height: 42, borderRadius: 15, overflow: 'hidden' }}><LoopPrint who={c.id} cols={3} rows={3} /></View> : <CAvatar name={c.members[0]?.name ?? c.title} h={c.members[0]?.hue ?? 180} size={42} uri={c.members[0]?.avatar} />} mark={c.group ? undefined : <Seals of={c.members[0]} side="hush" size={17} />} sub={typingNow ? 'typing…' : c.group ? memberWords(memberTotal(c)) : c.request ? 'Message request' : c.self ? $t('app.chat.screens.Chats.self_sub', 'Notes to yourself') : c.members[0]?.lastSeen ? (Date.now() - c.members[0].lastSeen < 120_000 ? 'online' : `last seen ${when(c.members[0].lastSeen)}`) : c.fadeSec ? `Fade Chat · ${c.fadeSec / 3600}h` : 'last seen hidden'} right={<View style={{ flexDirection: 'row', gap: 6 }}>
            <RoomMoodBadge mood={c.roomMood} onPress={() => showSettings(!settings)} />
            {callsOn && groupCallsOn && c.group ? <><CIconBtn name="phone" label={$t("app.chat.screens.Chats.group_voice_call", "Group voice call")} onPress={() => navigation.navigate('GroupCall', { convId: id, media: 'audio', title: c.title })} />{skyRoom ? null : <CIconBtn name="video" label={$t("app.chat.screens.Chats.group_video_call", "Group video call")} onPress={() => navigation.navigate('GroupCall', { convId: id, media: 'video', title: c.title })} />}</> : null}
            {callsOn && !c.group && !c.request && !c.self ? <>{audioOk ? <CIconBtn name="phone" label={$t("app.chat.screens.Chats.voice_call", "Voice call")} onPress={() => navigation.navigate('Call', { peer: c.members[0], media: 'audio' })} /> : null}{videoOk ? <CIconBtn name="video" label={$t("app.chat.screens.Chats.video_call", "Video call")} onPress={() => navigation.navigate('Call', { peer: c.members[0], media: 'video' })} /> : null}</> : null}
            {c.group && !skyRoom && !leanRoom ? <CIconBtn name="friends" label={$t("app.chat.screens.Chats.group_info", "Group info")} onPress={() => navigation.navigate('GroupInfo', { id })} /> : null}
            {skyRoom || leanRoom ? null : <CIconBtn name="search" label={$t("app.chat.screens.Chats.search_this_chat", "Search this chat")} onPress={() => navigation.navigate('ChatSearch', { convId: id })} />}
            <CIconBtn name="more" label={$t("app.chat.screens.Chats.chat_settings", "Chat settings")} onPress={() => (night && !settings ? setSheet(true) : showSettings(!settings))} /></View>} />
      </View>
      {c.group ? <CatchMeUpBar convId={id} navigation={navigation} /> : null}
      {night ? <NightSheet open={sheet} onClose={() => setSheet(false)} pal={night}
        head={<View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, marginBottom: 6 }}><NightFace name={c.title} seed={c.members[0]?.id ?? c.id} size={50} />
          <View style={{ flex: 1 }}><Text style={{ color: night.ink, fontWeight: '800', fontSize: vfs(17) }} numberOfLines={1}>{c.title}</Text>{c.group ? <Text style={{ color: night.soft, fontSize: vfs(13) }}>{memberWords(memberTotal(c))}</Text> : null}</View></View>}
        big={[{ icon: 'search', label: $t('app.chat.night.search', 'Search'), onPress: () => navigation.navigate('ChatSearch', { convId: id }) },
          { icon: 'camera', label: $t('app.chat.night.media', 'Media'), onPress: () => navigation.navigate('ChatMedia', { id: c.id, title: c.title }) },
          { icon: c.muted ? 'bell' : 'mute', label: c.muted ? $t('app.chat.night.unmute', 'Unmute') : $t('app.chat.night.mute', 'Mute'), onPress: () => { chat.patchConv(c.id, { muted: !c.muted }).then(() => show(c.muted ? $t('app.chat.night.unmuted', 'Sound is on again') : $t('app.chat.night.muted', 'Muted'))).catch(e => show(e.message, true)); } },
          { icon: 'moon', label: $t('app.chat.night.wallpaper', 'Wallpaper'), onPress: () => showSettings(true) }]}
        rows={[{ icon: 'gear', label: c.group ? $t('app.chat.night.group_info', 'Group info') : $t('app.chat.night.chat_info', 'Chat info'), note: $t('app.chat.night.everything', 'everything else'), onPress: () => (c.group ? navigation.navigate('GroupInfo', { id }) : showSettings(true)) },
          ...(leanRoom ? [{ icon: 'search' as const, label: $t('app.chat.screens.Chats.search_this_chat', 'Search this chat'), onPress: () => navigation.navigate('ChatSearch', { convId: id }) }] : []),
          { icon: 'pin', label: c.pinned ? $t('app.chat.night.unpin', 'Unpin') : $t('app.chat.night.pin', 'Pin to the top'), onPress: () => { chat.patchConv(c.id, { pinned: !c.pinned }).catch(e => show(e.message, true)); } },
          ...(c.group || c.self || !c.members[0]?.id ? [] : [{ icon: 'shield' as const, label: $t('app.chat.night.block', 'Block or report'), danger: true, onPress: () => navigation.navigate('SpeakUp', { target: { type: 'user', id: c.members[0].id } }) }])]} /> : null}
      <View style={{ flex: 1 }} onLayout={e => { listTop.current = e.nativeEvent.layout.y; }}><Ev motionKey="hush.wallpaper_change" kind="rise" trigger={c.wallpaper ?? c.wallpaperUrl} style={StyleSheet.absoluteFill}>{c.wallpaper || c.wallpaperUrl ? null : <MotionArt slot="admin.chat_wallpapers" motionKey="admin.chat_wallpapers" kind="fade" cover style={StyleSheet.absoluteFill} />}{sky2 ? <SkyWall land={sky2.land} /> : <Wallpaper value={c.wallpaper} url={c.wallpaperUrl} />}{sky2 || c.wallpaper || c.wallpaperUrl ? null : <RoomMoodWall mood={c.roomMood} />}</Ev>
      <ScrollView ref={scroll} style={{ flex: 1 }} keyboardShouldPersistTaps="handled" onScroll={onScroll} scrollEventThrottle={32} onScrollBeginDrag={() => { pos.drag = true; }} onContentSizeChange={onSize} onLayout={onView} refreshControl={<RefreshControl refreshing={olderBusy} onRefresh={pull} tintColor={CC.teal} colors={[CC.teal]} />} maintainVisibleContentPosition={HOLDS_ITSELF && !settings ? KEEP_SPOT : undefined} contentContainerStyle={{ paddingTop: S.sm, paddingHorizontal: vsp(18), paddingBottom: S.xl, opacity: placed || !kept || settings ? 1 : 0 }}>
        {more || olderErr ? <Pressable onPress={more ? loadOlder : pull} disabled={olderBusy} accessibilityRole="button" accessibilityState={{ busy: olderBusy }} style={{ alignSelf: 'center', minHeight: 44, justifyContent: 'center', paddingHorizontal: S.lg }}><Text style={{ fontWeight: '700', color: CC.teal }}>{olderBusy ? 'Loading older messages…' : olderErr ? $t('app.chat.screens.Chats.couldn_t_load_tap_to_try_again', 'Couldn’t load. Tap to try again') : $t('app.chat.screens.Chats.load_older_messages', 'Load older messages')}</Text></Pressable> : null}
        {settings ? <GoToDate find={goDay} /> : null}
        {settings ? <ConvSettings c={c} onDone={() => showSettings(false)} show={show} /> : null}
        {gcall && groupCallsOn ? <Pressable onPress={() => navigation.navigate('GroupCall', { convId: id, callId: gcall.callId, media: gcall.media, title: c.title })} accessibilityRole="button" accessibilityLabel={$t("app.chat.screens.Chats.join_the_group_call", "Join the group call")}
          style={{ flexDirection: 'row', alignItems: 'center', gap: 10, backgroundColor: CC.tealSoft, borderRadius: R.md, padding: S.md, marginBottom: 10 }}>
          <ChatIcon name={gcall.media === 'video' ? 'video' : 'phone'} size={20} color={CC.teal} />
          <Text style={{ flex: 1, fontWeight: '700', color: CC.ink }}>{gcall.media === 'video' ? 'Video' : 'Voice'} {$t("app.chat.screens.Chats.call_in_progress", "call in progress ·")} {gcall.participants?.length ?? 1} {$t("app.chat.screens.Chats.joined", "joined")}</Text>
          <Text style={{ fontWeight: '700', color: CC.teal }}>{$t("app.chat.screens.Chats.join", "Join")}</Text>
        </Pressable> : null}
        {c.group && !c.request ? <FamilyBoard cid={id} nameOf={nameOf} /> : null}
        {c.request ? (
          <CCard style={{ marginBottom: S.md, borderColor: CC.sun }}>
            {!c.group && c.members?.[0]?.id ? <SpamLine peer={c.members[0].id} /> : null}
            <Text style={ct.h3}>{c.group ? $t('app.chat.screens.Chats.added_to_group', 'You were added to this group') : $t("app.chat.screens.Chats.request_gate", "Request Gate")}</Text><Text style={[ct.small, { marginVertical: 6 }]}>{c.group ? $t('app.chat.screens.Chats.stay_or_leave', 'Stay in it, or leave. Writing here also means you stay.') : c.title} {c.group ? null : $t("app.chat.screens.Chats.isn_t_your_friend_yet_they_can_t_see_if_", "isn't your friend yet. They can't see if you've read this.")}</Text>
            <View style={{ flexDirection: 'row', gap: S.sm }}>
              <CBtn small title={$t("app.chat.screens.Chats.accept", "Accept")} kind="ink" style={{ flex: 1 }} onPress={() => run(() => chat.patchConv(id, { accept: true }), 'Accepted')} />
              {c.group ? <CBtn small title={$t('app.chat.screens.Chats.leave_group', 'Leave group')} kind="coral" style={{ flex: 1 }} onPress={() => run(async () => { await call('POST', `/conv/${id}/leave`); chat.refreshConvs().catch(() => {}); navigation.goBack(); })} /> : <CBtn small title={$t("app.chat.screens.Chats.block_report", "Block & report")} kind="coral" style={{ flex: 1 }} onPress={async () => { const peer = c.members[0]?.id; if (!peer) return;   // R114 port: both are sent and both results are said
                const r = await blockAndReport({ account: () => useSession.getState().activeId, block: () => block(peer, true), report: () => call('POST', '/reports', { target: peer, reason: 'Spam message request' }) });
                show(r.words, !r.ok); chat.refreshConvs().catch(() => {}); if (r.ok) { setShield(true); setTimeout(() => navigation.goBack(), moBlock ? 600 : 0); } }} />}
            </View>
          </CCard>) : null}
        {msgs.some(m => m.pinned) ? <Mo motionKey="hush.r72_hush_messages_pinned_bar_cycle" trigger={msgs.filter(m => m.pinned).length}><View style={{ backgroundColor: loopWorn() && roomGlass ? roomGlass.glass!.fill : CC.surface, borderRadius: loopWorn() ? 18 : 14, padding: vsp(10), marginBottom: 10, borderWidth: 1, borderColor: CC.line }}><Text style={ct.tiny}>{$t("app.chat.screens.Chats.pinned", "PINNED")}</Text>{msgs.filter(m => m.pinned).slice(-3).map(m => <Text key={m.id} numberOfLines={1} style={{ fontWeight: '700', marginTop: S.xs, color: CC.ink }}>• {shortWords(m.text)}</Text>)}</View></Mo> : null}
        {!netOn ? <View style={{ backgroundColor: CC.sunSoft, padding: vsp(10), borderRadius: 12, marginBottom: 10 }}><Text style={{ fontWeight: '700', color: CC.ink }}>{$t("app.chat.screens.Chats.you_re_offline_reading_saved_chats_new_m", "You're offline — reading saved chats. New messages send automatically when you're back.")}</Text></View> : null}
        <PlannedStrip convId={id} />
        {c.group ? <GroupWelcome id={id} pinned={msgs.filter(m => m.pinned).length} onOpenInfo={() => navigation.navigate('GroupInfo', { id })} /> : null}
        {(tap ? msgs : msgs.slice(-many)).map((m, i, shownMsgs) => albumsOn && inAlbumAfterFirst(shownMsgs, i) ? null : <StillRow key={m.id} on={rowOn(m, i, shownMsgs)} draw={() => <>{dateChipsOn && chipAbove(m.at, shownMsgs[i - 1]?.at) ? <Ev motionKey="hush.r72_hush_messages_date_chip_float" kind="rise" style={{ alignSelf: 'center', marginVertical: S.sm }}><Text accessibilityRole="header" style={{ color: CC.ink, backgroundColor: CC.tealSoft, borderRadius: R.sm, paddingHorizontal: vsp(10), paddingVertical: vsp(3), overflow: 'hidden', fontSize: vfs(12), fontWeight: '700' }}>{dayWords(m.at, Date.now(), $t("app.chat.screens.Chats.today", "Today"), $t("app.chat.screens.Chats.yesterday", "Yesterday"))}</Text></Ev> : null}{lineOn && m.id === unreadLine.current ? <Ev motionKey="hush.r72_hush_messages_new_messages_divider" kind="rise" style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, marginVertical: S.sm }}><View style={{ flex: 1, height: 1, backgroundColor: CC.teal }} /><Text style={{ color: CC.teal, fontSize: vfs(12), fontWeight: '700' }}>{$t("app.chat.screens.Chats.unread_messages", "Unread messages")}</Text><View style={{ flex: 1, height: 1, backgroundColor: CC.teal }} /></Ev> : null}{m.id === goTo.current ? <View key={tap} onLayout={e => { const y = e.nativeEvent.layout.y; if (goTo.current) { goTo.current = null; requestAnimationFrame(() => scroll.current?.scrollTo({ y: Math.max(0, y - 60), animated: moFound })); } }} /> : null}{(() => { const t = m.from !== 'me' && m.id === tipFor ? scamTip(m.plain ?? m.text) : null;  // curated #088: one tip per chat, on device
          return t ? <Ev motionKey="both.r132_safety_warn_banner" kind="drop" when trigger={t.tip}><View style={{ backgroundColor: CC.sunSoft, borderRadius: 12, padding: vsp(10), marginBottom: 6 }} accessibilityRole="alert"><Text style={{ fontWeight: '700', color: CC.ink }}>{$t("app.chat.screens.Chats.safety_tip", "Safety tip")}</Text><Text style={{ color: CC.ink, marginTop: 2 }}>{t.tip}</Text></View></Ev> : null; })()}
          <RowPlace near={near} id={m.id}><SwipeToReply on={(simple || pullOn) && !toApp && !m.deleted && !m.pending && !m.onPhone && m.kind !== 'system'} onReply={() => { setEditing(null); setReply(m); }} icon={<ChatIcon name="reply" size={20} color={CC.teal} />}><Mo motionKey="hush.r72_hush_chats_jump_to_message_scroll" trigger={tap && m.id === route.params?.at ? tap : undefined}><FarRow near={near} id={m.id} sig={rowSig(m, `${width}|${fs}|${autoDl}|${heartOn}|${!!loadedMedia[m.id]}|${albumsOn ? albumRun(shownMsgs, i).length : 0}|${layoutV2 ? runOf(shownMsgs, i) : ''}|${nicks[m.from] ?? ''}`)} keep={readAll || i >= shownMsgs.length - 12 || m.kind === 'voice' || !!m.pending || !!parseToken((m.enc ? m.plain : m.text) ?? '')} draw={() => m.kind === 'system' ? <SystemLine text={m.text} word={sky2?.word} /> : albumsOn && m.ref?.type === 'album' ? <AlbumGrid msgs={albumRun(shownMsgs, i)} me={m.from === 'me'} onLong={(x: any) => pick(x)} onOpen={(x: any) => x.attachment?.url && viewer.open({ uri: x.attachment.url, kind: mediaKind(x.attachment), caption: x.text || undefined })} /> : <Mo motionKey="hush.r72_hush_messages_selection_bubble_tint" trigger={sel?.id === m.id}><Bubble show={show} vanish={c.vanish} sky2={sky2} nameOf={(by: string) => c.members?.find((u: any) => u.id === by)?.name} peer={c.group ? undefined : c.title} run={layoutV2 ? runOf(shownMsgs, i) : undefined} mood={c.moodBubbles?.[m.from]} m={m} me={m.from === 'me'} theme={theme} fs={fs} hold={m.from !== 'me' && !autoDl && !loadedMedia[m.id]} onLoadMedia={() => setLoadedMedia(x => ({ ...x, [m.id]: true }))} name={c.group && m.from !== 'me' && !(layoutV2 && sameDaySender(shownMsgs[i - 1], m)) ? [nicks[m.from], nameOf(m.from)].filter(Boolean).join(' · ') : undefined} onLong={() => pick(m)}
          onVote={(i: number) => run(() => chat.msgAction(id, m.id, 'vote', { option: i }))} onOpen={() => isSealedOnce(m) ? act.current.openSealedOnce(m) : run(async () => { const r = await chat.msgAction(id, m.id, 'open'); show(r?.text ? `"${r.text}" — ${viewsText(r.viewsLeft)}` : 'Opened'); })}
          onBroken={() => chat.refreshMsg(id, m.id)}
          onTap={heartOn && !toApp ? (one?: () => void) => taps(m.id, one, () => { if (heartable(m)) { buzz(); run(() => chat.msgAction(id, m.id, 'react', { moji: HEART_MOJI })); } }) : undefined}
          onMedia={() => m.attachment?.url && viewer.open({ uri: m.attachment.url, kind: mediaKind(m.attachment), caption: m.text || undefined })}
          onSealedOpen={(uri: string, kind: 'image' | 'video') => viewer.open({ uri, kind, caption: m.plain || undefined })}
          onSnap={() => (m.ref as any)?.type !== 'voiceOnce' && useConfig.getState().cfg.features?.['peekHold' as never] === true ? navigation.navigate('SnapView', { peek: true, msgId: m.id, convId: id, kind: m.attachment?.kind ?? 'image' }) : run(async () => { const r = await chat.openSnap(id, m.id); navigation.navigate('SnapView', { url: r.mediaUrl, kind: (m.ref as any)?.type === 'voiceOnce' ? 'audio' : r.message?.attachment?.kind ?? m.attachment?.kind, sec: m.durationSec ?? m.attachment?.durationSec, msgId: m.id, convId: id, showSec: r.showSec, replaysLeft: r.replaysLeft, look: r.look }); })}
          onRef={() => m.ref?.bill || m.ref?.order ? (p => navigation.navigate(p.name, p.params))(billPage(m.ref, billsOn)) : m.ref && (m.ref.type === 'mood' || pageSideOpen('glow')) && (m.ref.type === 'mood' ? (m.ref.gone ? undefined : navigation.navigate('StatusView', { id: m.ref.id })) : switchModule(navigation, 'social', m.ref.type === 'learn' ? { screen: (m.ref as any).gone ? 'LearnRouteHome' : 'LearnRouteDetail', params: { id: m.ref.id } } : m.ref.type === 'profile' ? { screen: 'CreatorProfile', params: { id: m.ref.id } } : m.ref.type === 'loop' ? { screen: 'LoopDetail', params: { id: m.ref.id } } : m.ref.type === 'lifereel' ? { screen: 'LifeReel', params: { id: m.ref.id } } : { screen: 'Main' }))}
          onId={(h: string) => chat.lookup(h).then(u => chat.newConv([u.id])).then(cv => navigation.navigate('ChatRoom', { id: cv.id })).catch(e => show(e.message, true))} /></Mo>} /></Mo></SwipeToReply></RowPlace>{actsOn && !toApp && !m.deleted && m.kind === 'text' && !(m.ref as any)?.order && (m.ref as any)?.type !== 'shop' && i >= shownMsgs.length - 60 ? <MsgActs text={m.enc ? m.plain : m.text} at={m.at} me={m.from === 'me'} convId={id} navigation={navigation} show={show} /> : null}{m.wordLink && m.from !== 'me' && !m.deleted ? <WordLinkBar w={m.wordLink} show={show} /> : null}{toApp ? null : <FileAskLine m={m} onSend={() => { setReply(m); setAttach(true); }} />}{chainOn && m.ref?.type === 'photoChain' ? <ChainBar convId={id} msgId={m.id} me={m.from === 'me'} onReply={() => { setReply(m); act.current.sendMedia('gallery', 'images', false, m); }} onOpen={(uri: string) => viewer.open({ uri, kind: 'image' })} /> : null}{m.deleted ? null : (m.ref as any)?.liveLocation ? <LiveCard sid={(m.ref as any).liveLocation.id} until={(m.ref as any).liveLocation.until} me={m.from === 'me'} show={show} conv={c.id} /> : (m.ref as any)?.upiSplit ? <SplitCard sid={(m.ref as any).upiSplit.id} me={m.from === 'me'} show={show} /> : (m.ref as any)?.upiRequest ? <UpiCard rid={(m.ref as any).upiRequest.id} cid={id} me={m.from === 'me'} show={show} /> : (m.ref as any)?.order && lastOrder[(m.ref as any).order.id] === m.id ? <OrderCard key={m.id} oid={(m.ref as any).order.id} me={m.from === 'me'} show={show} /> : null}</>} />)}
        {devLines.map((l, k) => <Text key={`dl${k}`} accessibilityRole="alert" style={[ct.small, { textAlign: 'center', color: CC.coral, marginVertical: S.xs }]}>{l}</Text>)}
        {!msgs.length && c.last && olderLeft === undefined ? (netOn ? <Text style={[ct.small, { textAlign: 'center' }]}>{$t("app.chat.screens.Chats.loading", "Loading…")}</Text> : null) : !msgs.length ? <Text style={[ct.small, { textAlign: 'center', marginTop: 30 }]}>{$t("app.chat.screens.Chats.no_messages_yet_say_hi", "No messages yet — say hi.")}</Text> : null}
      </ScrollView>
      {/* over the list itself, so the typing box and the keyboard never cover them */}
      {typingNow ? <View accessibilityLiveRegion="polite" accessibilityLabel={`${c.group ? 'Someone' : c.title} is typing`} style={{ position: 'absolute', left: 14, bottom: S.sm, flexDirection: 'row', gap: S.xs, backgroundColor: CC.surface, borderRadius: R.md, paddingHorizontal: S.md, paddingVertical: S.sm }}>
        {[0, 1, 2].map(d => <Fx key={d} on={moTyping} kind="nudge"><View style={{ width: 6, height: 6, borderRadius: 3, backgroundColor: CC.inkSoft }} /></Fx>)}</View> : null}
      {mentionOn && mentionAt && near.boxes[mentionAt] ? <Mo motionKey="hush.r72_hush_messages_mention_jump_arrow" now trigger={mentionAt} style={{ position: 'absolute', right: 14, bottom: 66 }}><Pressable onPress={() => { const b = near.boxes[mentionAt]; if (!b) return; pos.atEnd = false; setMentionAt(null); scroll.current?.scrollTo({ y: Math.max(0, b.y - 60), animated: !reduceMotion() }); }} accessibilityRole="button" accessibilityLabel={$t("app.chat.screens.Chats.jump_to_mention", "Go to the message that mentions you")} style={{ minWidth: 44, height: 44, paddingHorizontal: S.md, borderRadius: R.lg, backgroundColor: CC.teal, alignItems: 'center', justifyContent: 'center', elevation: 4 }}><Text style={{ color: inkOn(CC.teal), fontWeight: '800' }}>@</Text></Pressable></Mo> : null}
      {jump && !settings ? <Fx on={moJump} kind="pop" style={{ position: 'absolute', right: 14, bottom: S.md }}><Pressable onPress={() => { pos.atEnd = true; setJump(false); scroll.current?.scrollToEnd({ animated: !reduceMotion() }); }} accessibilityRole="button" accessibilityLabel={$t("app.chat.screens.Chats.jump_to_the_newest_message", "Jump to the newest message")}
        style={{ width: 44, height: 44, borderRadius: R.lg, backgroundColor: CC.teal, alignItems: 'center', justifyContent: 'center', elevation: 4 }}><View style={{ transform: [{ rotate: turn('-90deg') }] }}><ChatIcon name="back" size={20} color={inkOn(CC.teal)} /></View></Pressable></Fx> : null}</View>
      {sel ? (() => {
        const note = sel.onPhone ? <Text style={[ct.small, { marginBottom: 10 }]}>{$t('app.chat.screens.Chats.on_phone_only', 'This text has left our server. It is only on your two phones now.')}</Text> : null;
        const emoji = sel.onPhone ? null : <Ev motionKey="hush.long_press_menu" kind="pop"><View style={{ flexDirection: 'row', justifyContent: 'space-between', marginBottom: 10 }}><MoodQuickBar onPick={tok => { run(() => chat.msgAction(id, sel.id, 'react', { moji: MOOD_REACT_MOJI, tok })); setSel(null); }}>{quickReactions(recentR).map(r => <Pressable accessibilityRole="button" key={r} onPress={() => { useRecentReactions.getState().use(r); run(() => chat.msgAction(id, sel.id, 'react', { moji: r })); setSel(null); }} accessibilityLabel={`${$t('app.chat.SendFx.react', 'React')} ${mojiName('bubble', r)}`}><BubbleMoji id={r} size={40} /></Pressable>)}</MoodQuickBar><Pressable accessibilityRole="button" onPress={() => { setLib(sel); setSel(null); }} accessibilityLabel={$t("app.chat.screens.Chats.more_reactions", "More reactions")} style={{ width: 40, height: 40, borderRadius: 12, backgroundColor: CC.tealSoft, alignItems: 'center', justifyContent: 'center' }}><ChatIcon name="plus" size={20} color={CC.teal} /></Pressable></View></Ev>;
        const chips = <>
            {sel.onPhone ? null : <>
            {ext && sel.reactions?.length ? <CChip icon="heart" label={`Reactions (${sel.reactions.length})`} onPress={() => { const who = sel.reactions.map(r => r.by === 'me' ? 'You' : r.by === 'someone' ? 'Someone' : c.members.find(mm => mm.id === r.by)?.name ?? $t('app.chat.screens.Chats.someone', 'Someone')); show(who.join(', ')); setSel(null); }} /> : null}{/* CAT10K M020 reaction summary (respects private reactions) */}
            <CChip key="reply" icon="reply" label={$t("app.chat.screens.Chats.reply", "Reply")} onPress={() => { setReply(sel); setSel(null); }} />
            {fxAgain(sel) ? <CChip icon="send" label={$t('app.chat.SendFx.play_again', 'Play the effect again')} onPress={() => { const go = fxAgain(sel); setSel(null); go?.(); }} /> : null}
            {ext && selfieOn && !sealMedia && !sel.pending ? <CChip icon="camera" label={$t("app.chat.screens.Chats.react_selfie", "Selfie")} onPress={() => { const to = sel.id; setSel(null); sendSelfie(to); }} /> : null}
            {privOn && c.group && sel.from !== 'me' && !sel.deleted && !sel.pending && !sel.enc && !['system', 'snap', 'viewonce'].includes(sel.kind) ? <CChip icon="lock" label={$t("app.chat.screens.Chats.reply_privately", "Reply privately")} onPress={() => { const m = sel; setSel(null); run(async () => { const d = await chat.newConv([m.from]); navigation.push('ChatRoom', { id: d.id, privately: { id: m.id, group: c.title, text: m.text } }); }); }} /> : null}
            {ext && threadsOn && c.group ? <CChip icon="reply" label={$t("app.chat.screens.Chats.reply_in_thread", "Reply in thread")} onPress={() => { navigation.navigate('GroupThread', { convId: id, rootId: (sel as any).threadRoot || sel.id, title: c.title }); setSel(null); }} /> : null}
            {rajiFor(sel) ? <CChip key="raji" icon="spark" label={$t('app.chat.screens.Chats.ask_raji', 'Ask RAJI')} onPress={async () => { const m = sel, may = rajiFor(m); setSel(null);      // nothing is sent here: RAJI opens with the words in its box, and the person presses Ask
              if (may === 'ask' && !(await confirm({ title: $t('app.chat.screens.Chats.ask_raji_sealed', 'Take this text out of the encrypted chat?'), message: $t('app.chat.screens.Chats.ask_raji_note', 'RAJI is not part of this chat. If you ask, the text of this one message goes to our server, so RAJI can answer you. Nothing else from the chat goes with it.'), ok: $t('app.chat.screens.Chats.ask_raji', 'Ask RAJI') }))) return;
              navigation.navigate('RajiAsk', { text: ((m.enc ? m.plain : m.plain ?? m.text) ?? '').trim() }); }} /> : null}
            {ext ? <CChip key="star" icon="star" label={sel.starred ? 'Unstar' : 'Star'} onPress={() => { run(() => chat.msgAction(id, sel.id, 'star')); setSel(null); }} /> : null}
            {ext ? <CChip key="pin" icon="pin" label={sel.pinned ? 'Unpin' : 'Pin'} onPress={() => { run(() => chat.msgAction(id, sel.id, 'pin')); setSel(null); }} /> : null}
            {ext && frankOn && sel.from !== 'me' && (sel as any).enc?.fc ? <CChip icon="shield" label={$t("app.chat.screens.Chats.report_proven", "Report with proof")} onPress={() => { const m = sel; setSel(null); run(async () => { const { frankKey } = await import('../e2ee'); const k = await frankKey((m as any).enc, (c.members as any)[0]?.id ?? ""); if (!k) throw new Error($t("app.chat.screens.Chats.report_proven_none", "This message can't be proven. Report the person instead.")); await call('POST', `/conv/${id}/messages/${m.id}/report-proven`, { text: k.text, fk: k.fk, reason: 'Reported message' }); }, $t("app.chat.screens.Chats.report_proven_done", "Reported with proof. Only this message is shared with the safety team.")); }} /> : null}
            {mayCopyOrForward(sel) && !keptPrivate(c) && !((sel as any).noForward && sel.from !== 'me') ? <CChip key="forward" icon="forward" label={$t("app.chat.screens.Chats.forward", "Forward")} onPress={() => { setFwd(sel); setSel(null); }} /> : null}
            {copyOn && !sel.deleted && !keptPrivate(c) && mayCopyOrForward(sel) ? <CChip key="copy" icon="share" label={$t("app.chat.screens.Chats.copy", "Copy")} onPress={() => { Clipboard.setStringAsync(moodRoom ? moodPlain(sel.text) : sel.text).then(() => show($t('app.chat.screens.Chats.copied', 'Copied'))); setSel(null); }} /> : null}
            {ext && keepOn && sel.expiresAt && !sel.deleted && !sel.pending && sel.kind !== 'viewonce' && sel.kind !== 'snap' ? <CChip icon="check" label={$t("app.chat.screens.Chats.keep", "Keep in chat")} onPress={() => { const m = sel; setSel(null); run(async () => { await call('POST', `/messages/${m.id}/keep`); await chat.resync(id); }, m.from === 'me' ? $t("app.chat.screens.Chats.kept", "Kept") : $t("app.chat.screens.Chats.kept_told", "Kept. They are told, and can undo it.")); }} /> : null}
            {ext && (sel as any).kept && (sel as any).canUnkeep ? <CChip icon="fade" label={$t("app.chat.screens.Chats.unkeep", "Let it disappear")} onPress={() => { const m = sel; setSel(null); run(async () => { await call('POST', `/messages/${m.id}/unkeep`); await chat.resync(id); }); }} /> : null}
            {ext && copyOn && notesOn && !keptPrivate(c) && canNote(sel, c, vaultNow()) && !parseToken(sel.text) && !parseSticker(sel.text) && !parseCustom(sel.text) ? <CChip icon="edit" label={$t("app.chat.screens.Chats.save_to_notes", "Save to my notes")} onPress={() => { const m = sel; setSel(null); run(() => call('POST', '/me/notes', { title: c.title.slice(0, 120) || null, body: m.text.slice(0, 10000) }), $t("app.chat.screens.Chats.saved_to_notes", "Saved to your notes")); }} /> : null}
            {ext && phraseOn && sel.kind === 'text' ? <CChip icon="globe" label={$t("app.chat.screens.Chats.phrasebook", "Phrasebook")} onPress={() => { const hi = phrasebook(sel.text, 'hi'), ta = phrasebook(sel.text, 'ta'), en = phrasebook(sel.text, 'en'); setTr({ text: sel.text, out: [hi && `हिन्दी: ${hi}`, ta && `தமிழ்: ${ta}`, en && `English: ${en}`].filter(Boolean).join('\n') || null }); setSel(null); }} /> : null}
            {ext && sel.from !== 'me' && !sel.deleted ? <CChip icon="close" label={$t("app.chat.screens.Chats.report", "Report")} onPress={() => { setReporting(sel); setSel(null); }} /> : null}
            {ext && c.group && sel.from !== 'me' && !sel.deleted ? <CChip icon="friends" label={$t("app.chat.screens.Chats.tell_group_admins", "Tell group admins")} onPress={() => { const m = sel; setSel(null); run(() => call('POST', `/conv/${id}/group/reports`, { messageId: m.id, reason: 'spam' }), 'Group admins will review it — they won\'t see that it was you'); }} /> : null}
            {ext && remindOn && !sel.deleted && (sel.plain ?? sel.text) ? <CChip icon="bell" label={$t("app.chat.screens.Chats.remind_me", "Remind me")} onPress={() => { setRemindFor(sel); setSel(null); }} /> : null}
            {ext && sel.editCount && !sel.deleted ? <CChip icon="edit" label={$t("app.chat.EditHistory.title", "Edit history")} onPress={() => { setHist(sel.id); setInfoId(null); setSel(null); }} /> : null}
            {ext ? <CChip key="info" icon="clock" label={$t("app.chat.screens.Chats.info", "Info")} onPress={() => { if (infoOn && sel.from === 'me' && !sel.deleted && !sel.pending && !sel.failed) { setInfoId(sel.id); setHist(null); } else show(`${sel.from === 'me' ? 'Sent' : 'Received'} ${dateTime(sel.at, { day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit' })}${sel.edited ? ' · edited' : ''}${sel.expiresAt ? ' · fades' : ''}`); setSel(null); }} /> : null}
            {sel.from === 'me' && sel.kind === 'text' && !sel.enc && !sel.deleted ? <CChip key="edit" icon="edit" label={`Edit (${editMin} min)`} onPress={() => { setEditing(sel); setTxt(sel.text); setSel(null); }} /> : null}
            {sel.from === 'me' && !sel.deleted ? <CChip key="deleteAll" icon="undo" label={`Delete for everyone (${undoMin} min)`} onPress={async () => { const m = sel; setSel(null); if (simple && !(await confirm({ title: $t("app.chat.screens.Chats.delete_all_ask", "Delete this message for everyone?"), message: $t("app.chat.screens.Chats.copies_note", "Deleting can’t remove copies already received."), ok: $t("app.chat.screens.Chats.delete", "Delete"), destructive: true }))) return; run(() => chat.undo(id, m.id), 'Message unsent'); }} /> : null}</>}
            <CChip key="delete" icon="close" label={$t("app.chat.screens.Chats.delete_for_me", "Delete for me")} onPress={() => { const m = sel; setSel(null);  // EM-14-017: 5 s to undo before the server hides it
              useChat.setState(x => ({ msgs: { ...x.msgs, [id]: (x.msgs[id] ?? []).filter(y => y.id !== m.id) } }));
              const t = setTimeout(() => { call('POST', `/messages/${m.id}/hide`).catch(() => chat.openConv(id)); }, 5200);
              show($t('app.chat.screens.Chats.deleted_for_you', 'Deleted for you'), false, () => { clearTimeout(t); chat.openConv(id); }); }} />
            {!ext ? <CChip key="more" icon="more" label={$t("app.chat.screens.Chats.more", "More")} onPress={() => setSelMore(true)} /> : null}
            <CChip key="close" icon="close" label={$t("app.chat.screens.Chats.close", "Close")} onPress={() => setSel(null)} />
        </>;
        const near1 = near.boxes[sel.id];      // the list beside the message, or the sheet as before (chatMenuList OFF)
        return menuList ? <MsgMenu key={sel.id} note={note} emoji={emoji} onReact={sel.onPhone ? undefined : () => { setLib(sel); setSel(null); }} onClose={() => setSel(null)} mine={sel.from === 'me'} at={near1 ? { top: listTop.current + near1.y - pos.y, h: near1.h } : null} inset={{ top: insTop, bottom: Math.max(ins.bottom, 10) }}>{chips}</MsgMenu>
          : <View style={s.sheet}>{note ?? emoji}<View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{chips}</View></View>; })() : null}
      {remindFor ? (  // curated #029: a reminder to yourself about this message (Remind Them add-on). End-to-end encrypted text is never put in the note.
        <View style={s.sheet} accessibilityViewIsModal>
          <Text style={ct.h3} accessibilityRole="header">{$t("app.chat.screens.Chats.remind_me_about_this", "Remind me about this")}</Text>
          <Text style={[ct.small, { marginVertical: 6 }]} numberOfLines={2}>“{shortWords(remindFor.plain ?? remindFor.text)}”</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
            {(() => { const now = new Date(); const at = (d: number, h: number) => { const x = new Date(now); x.setDate(x.getDate() + d); x.setHours(h, 0, 0, 0); return x.getTime(); };
              const opts: [string, number][] = [['In 1 hour', Date.now() + 3600_000], ['This evening 8 pm', at(0, 20)], ['Tomorrow 9 am', at(1, 9)], ['In a week', at(7, 9)]];
              return opts.filter(([, t]) => t > Date.now() + 60_000).map(([l, t]) => <CChip key={l} icon="clock" label={l} onPress={() => { const m = remindFor; setRemindFor(null);
                run(() => call('POST', '/addons/b8/reminders', { to: useSession.getState().activeId ?? '', note: m.enc ? `A message in ${c.title}` : `${c.title}: ${shortWords(m.text).slice(0, 180)}`, dueAt: t }), `Reminder set · ${l.toLowerCase()}`); }} />); })()}
            <CChip icon="close" label={$t("app.chat.screens.Chats.cancel", "Cancel")} onPress={() => setRemindFor(null)} />
          </View>
        </View>) : null}
      {onceView ? <SealedOnceView style={s.sheet} text={onceView.text} media={onceView.media} onClose={closeOnce} onReport={cat => { const v = onceView; run(async () => {
        await speakUp(call, useSession.getState().activeId, { category: cat, targetType: 'message', targetId: v.m.id, details: `Reported message: ${v.text}`.slice(0, 2000), evidence: v.media.length ? await (await import('../sealMedia')).evidenceOf(v.media) : [], urgent: cat === 'self_harm' });
        closeOnce(); }, 'Reported — thank you. You can also block this person from the chat menu.'); }} /> : null}
      {reporting ? (  // curated #010: report one message. Only what the reporter can already read is shared, and only after they choose to.
        <View style={s.sheet} accessibilityViewIsModal>
          <Text style={ct.h3} accessibilityRole="header">{$t("app.chat.screens.Chats.report_this_message", "Report this message")}</Text>
          <Text style={[ct.small, { marginVertical: 6 }]} numberOfLines={3}>“{reporting.enc ? reporting.plain ?? '' : reporting.enc ? reporting.plain ?? '' : reporting.text}”</Text>{reporting.media?.length ? <Text style={[ct.small, { marginBottom: 6 }]}>{$t("app.chat.screens.Chats.report_sealed_media", "Its encrypted photos or videos are opened on this phone and a copy goes with the report.")}</Text> : null}
          <Text style={[ct.small, { marginBottom: S.sm }]}>{$t("app.chat.screens.Chats.the_text_of_this_one_message_is_shared_w", "The text of this one message is shared with LoopVib safety staff so they can review it. Nothing else from this chat is shared. They won't be told who reported it.")}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
            {([['harassment', 'Harassment'], ['scam', 'Scam or fraud'], ['impersonation', 'Pretending to be someone'], ['intimate_imagery', 'Intimate images'], ...(deepfakeOn ? [['deepfake', $t("app.chat.screens.Chats.deepfake", "Made-up picture, video or voice")]] : []), ['self_harm', 'Self-harm concern'], ['other', 'Something else']] as [string, string][]).map(([cat, label]) =>
              <CChip key={cat} label={label} onPress={() => { const m = reporting; setReporting(null); run(async () => speakUp(call, useSession.getState().activeId, { category: cat, targetType: 'message', targetId: m.id, details: `Reported message: ${m.enc ? m.plain ?? '' : m.enc ? m.plain ?? '' : m.text}`.slice(0, 2000), evidence: m.media?.length ? await (await import('../sealMedia')).evidenceOf(m.media) : [], urgent: cat === 'self_harm' }), 'Reported — thank you. You can also block this person from the chat menu.'); }} />)}
            <CChip icon="close" label={$t("app.chat.screens.Chats.cancel", "Cancel")} onPress={() => setReporting(null)} />
          </View>
        </View>) : null}
      <ReactionSheet kind="bubble" open={!!lib} onClose={() => setLib(null)} onPick={m => { if (!lib) return; useRecentReactions.getState().use(m); run(() => chat.msgAction(id, lib.id, 'react', { moji: m })); }} onPickToken={tok => { if (lib) run(() => chat.msgAction(id, lib.id, 'react', { moji: MOOD_REACT_MOJI, tok })); }} />
      {tr ? <View style={s.sheet}><Text style={ct.h3}>{$t("app.chat.screens.Chats.phrasebook", "Phrasebook")}</Text><Text style={[ct.small, { marginVertical: 6 }]}>“{tr.text}”</Text><Text style={{ fontWeight: '700', lineHeight: 22, color: CC.ink }}>{tr.out ?? 'Not in the phrasebook. Full translation needs a translation service, which isn\'t connected yet.'}</Text><CBtn small kind="ghost" title={$t("app.chat.screens.Chats.close", "Close")} style={{ marginTop: 10 }} onPress={() => setTr(null)} /></View> : null}
      {infoOf ? <Mo motionKey="hush.r72_hush_messages_message_info_sheet" now trigger={infoOf.id}><View style={s.sheet}><MessageInfo m={infoOf} onClose={() => setInfoId(null)} /></View></Mo> : null}
      {histOf ? <View style={s.sheet}><EditHistory m={histOf} copy={copyOn} onClose={() => setHist(null)} /></View> : null}
      {fwd ? (
        <View style={s.sheet}><Text style={[ct.h3, { marginBottom: S.sm }]}>{$t("app.chat.screens.Chats.forward_to", "Forward to…")}</Text>
          {useChat.getState().convs.filter(x => shown(x.id) && x.id !== id && !x.request).slice(0, 6).map(x => <Ev key={x.id} motionKey="hush.forward" kind="slide"><CRow icon="chats" title={x.title} onPress={() => { run(async () => { const r = await chat.forward(id, fwd.id, x.id); if (r && r.keyChanged) show(keyChangedWarning(x.title), true); else show(`Forwarded to ${x.title}`); }); setFwd(null); }} /></Ev>)}
          <CBtn small kind="ghost" title={$t("app.chat.screens.Chats.cancel", "Cancel")} onPress={() => setFwd(null)} /></View>) : null}
      {c.canPost === false ? <Text accessibilityRole="text" style={[ct.small, { textAlign: 'center', padding: S.md, paddingBottom: Math.max(ins.bottom, S.md) }]}>{$t('app.chat.screens.Chats.only_admins_post', "Only admins and people they pick can post here. You can still read everything.")}</Text> : null}
      <TouchInvite c={c} /><KiteInvite c={c} /><BoardBar convId={id} />{c.shopOrder ? <OrderStrip c={c} show={(x, k) => show(x, k === 'err')} /> : null}
      <View onLayout={e => setCompH(Math.round(e.nativeEvent.layout.height))} style={[s.composerWrap, c.canPost === false && { display: 'none' }, roomGlass && { backgroundColor: 'transparent' }, typing && { borderTopWidth: 3, borderTopColor: typing.bar }, { paddingBottom: kbOpen ? 8 : Math.max(ins.bottom, 10) + 4 }]}>
        {reply || editing ? <Mo motionKey="hush.r72_hush_messages_reply_preview_dismiss" now trigger={reply?.id ?? editing?.id}><View style={s.replyBar}><Ev motionKey="hush.edit_message" kind="pop" when={!!editing}><Ev motionKey="hush.quoted_reply" kind="pop" when={!!reply && !editing}><ChatIcon name={editing ? 'edit' : 'reply'} size={16} color={CC.teal} /></Ev></Ev><Text style={[ct.small, { flex: 1 }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{editing ? 'Editing message' : <>{`Replying to ${nameOf(reply!.from)}: `}<MoodLine s={shortWords(reply!.text)} hushed={isHideFx(reply!.effect) && reply!.from !== 'me' && !isOpened(reply!.id)} size={16} /></>}</Text><Pressable accessibilityRole="button" accessibilityLabel={$t("app.chat.screens.Chats.close", "Close")} hitSlop={12} onPress={() => { setReply(null); setEditing(null); setTxt(''); }}><ChatIcon name="close" size={16} color={CC.inkSoft} /></Pressable></View></Mo> : null}
        <EditNotice m={editing} />
        {priv && privOn ? <View style={s.replyBar}><ChatIcon name="lock" size={16} color={CC.aqua} /><Text style={[ct.small, { flex: 1 }]} numberOfLines={2}>{$t("app.chat.screens.Chats.from_group", "From {group}").replace('{group}', priv.group)}: “{priv.text}”</Text>
          <Pressable accessibilityRole="button" onPress={() => setPriv(null)} hitSlop={14} accessibilityLabel={$t("app.chat.screens.Chats.drop_private", "Don't answer that message")}><ChatIcon name="close" size={16} color={CC.inkSoft} /></Pressable></View> : null}
        {mode !== 'text' ? <View style={s.replyBar}><Ev motionKey="hush.send_later" kind="pop" when={mode === 'later'}><Ev motionKey="hush.view_once" kind="pop" when={mode === 'viewonce'}><ChatIcon name={mode === 'poll' ? 'poll' : mode === 'later' ? 'clock' : 'eye'} size={16} color={CC.aqua} /></Ev></Ev><Text style={[ct.small, { flex: 1 }]}>{mode === 'poll' ? 'Quick Poll' : mode === 'later' ? $t('app.chat.screens.Chats.send_later_delivers_in_1_hour', 'Send Later · delivers in 1 hour') : $t('app.chat.screens.Chats.view_once', 'View once')}</Text>{mode === 'viewonce' && once !== 'sealed' ? (['once', 'three', 'hour'] as const).map(k => <CChip key={k} label={k === 'once' ? 'Once' : k === 'three' ? '3 views' : '1 hour'} active={peek === k} onPress={() => setPeek(k)} />) : null}<Pressable accessibilityRole="button" accessibilityLabel={$t("app.chat.screens.Chats.close", "Close")} hitSlop={12} onPress={() => setMode('text')}><ChatIcon name="close" size={16} color={CC.inkSoft} /></Pressable></View> : null}
        {slashOn && txt.startsWith('/') ? <View style={s.attach}>{SLASH.filter(x => x.cmd.startsWith(txt.split(' ')[0])).map(x => <CChip key={x.cmd} label={x.hint} onPress={() => setTxt(x.cmd + ' ')} />)}</View> : null}
        {!simple && !txt && mode === 'text' && !editing ? <ScrollView horizontal showsHorizontalScrollIndicator={false} keyboardShouldPersistTaps="handled" style={{ flexGrow: 0, marginBottom: S.sm }} contentContainerStyle={{ gap: S.sm }}>{(suggestOn(chipsOn, prefs.suggest) ? smartReplies : () => [])((m => m?.plain ?? m?.text)([...msgs].reverse().find(m => m.from !== 'me'))).map(r => <CChip key={r} label={r} icon="spark" onPress={() => onType(r)} />)}{showQuick ? prefs.quick.map(q => <CChip key={q} label={q} onPress={() => run(() => sendCard(q))} />) : null}<CChip label={showQuick ? $t('app.chat.screens.Chats.hide_quick', 'Hide quick') : $t('app.chat.screens.Chats.quick_replies', 'Quick replies')} icon="spark" onPress={() => setShowQuick(!showQuick)} /></ScrollView> : null}
        {tanglishOn && !picked && mode === 'text' ? (() => { const h = tanglish(txt); return h ? <View style={s.attach}><CChip label={`${h.from} → ${h.to}`} onPress={() => onType(applyHinglish(txt, h))} /></View> : null; })() : null}
        {indicOn && mode === 'text' ? (() => { const h = indic(txt, typingScript); return h ? <View style={s.attach}><CChip label={`${h.from} → ${h.to}`} onPress={() => onType(applyHinglish(txt, h))} /></View> : null; })() : null}
        {hinglishOn && !picked && mode === 'text' ? (() => { const h = hinglish(txt); return h ? <View style={s.attach}><CChip label={`${h.from} → ${h.to}`} onPress={() => onType(applyHinglish(txt, h))} /></View> : null; })() : null}
        {mode === 'text' && !editing ? <SuggestBar text={txt} kind="bubble" f={mf} onPick={m => run(() => sendCard(stickerToken('bubble', m)))} /> : null}
        {mode === 'poll' ? (<View style={{ paddingHorizontal: S.xs }}><CInput placeholder={$t("app.chat.screens.Chats.poll_question", "Poll question")} value={pollQ} onChangeText={setPollQ} /><CInput placeholder={$t("app.chat.screens.Chats.options_comma_separated", "Options, comma separated")} value={pollO} onChangeText={setPollO} />{sealedOn ? null : <PollPics options={pollO.split(',').map(x => x.trim()).filter(Boolean)} pics={pollPics} onChange={setPollPics} onError={m => show(m, true)} />}<QuizPick options={pollO.split(',').map(x => x.trim()).filter(Boolean)} right={quizRight} why={quizWhy} onRight={setQuizRight} onWhy={setQuizWhy} /></View>) : null}
        {wayAsk && wayOn ? <PlaceAsk one={!!cards.placeDrop} send={sendCard} show={show} onClose={() => setWayAsk(false)} /> : null}
        {thingAsk && thingsOn && !sealed && !sealedOn ? <ThingsPick cid={id} show={show} onClose={() => setThingAsk(false)} /> : null}
        {liveAsk && liveHere && !v3 ? <LiveAsk coded={sealed} cid={id} show={show} onClose={() => setLiveAsk(false)} /> : null}
        {upiAsk && upiOn && !sealed && !c.group ? <UpiAsk cid={id} show={show} onClose={() => setUpiAsk(false)} /> : null}
        {tableOpen && upiOn && !sealed && c.group ? <DishTable cid={id} members={c.members} show={show} onClose={() => setTableOpen(false)} /> : null}
        {pickContact ? (
          <Ev motionKey="hush.contact_card" kind="rise" style={s.attach}>
            {friends.length ? friends.slice(0, 30).map(f => <CChip key={f.id} icon="user" label={f.name} onPress={() => { setPickContact(false); run(() => chat.send(id, { text: '', kind: 'contact', contactId: f.id } as any)); }} />)
              : <PartEnd part="friends" none={<Text style={ct.small}>{$t("app.chat.screens.Chats.add_friends_first_to_share_them", "Add friends first to share them.")}</Text>} />}
            <CChip icon="close" label={$t("app.chat.screens.Chats.cancel", "Cancel")} onPress={() => setPickContact(false)} />
          </Ev>) : null}
        {gifOpen ? <GifPicker onClose={() => setGifOpen(false)} onPick={url => { setGifOpen(false); run(() => chat.send(id, { text: '', kind: 'file', attachment: { url } } as any)); }} /> : null}
        <Mo motionKey="hush.r72_hush_messages_attach_sheet_rise" trigger={attach}>{attach ? (
          <View>
            {once === 'hidden' ? <Text style={ct.small}>{$t('app.chat.screens.Chats.once_hidden', 'View-once isn’t available in this encrypted chat yet, so its button is hidden.')}</Text> : null}
            {sealedOn ? <Text style={ct.small}>{sealedWhy}</Text> : null}
            {gridOn ? <TrayGrid tiles={trayTiles({ avail: (k: string) => (k !== 'stickers' || stickersOn) && (k !== 'avatar-stickers' || (avStickersOn && !sealed)) && (k !== 'moji-favs' || mojiFavsOn) && (k !== 'date' || notesOn) && (k !== 'later' || !laterShut), admin: (k: string) => sectionShownByAdmin(secCfg, 'AttachSheet', k), hidden: trayHidden, editing: trayEdit })}
              picked={trayPick} hidden={trayHidden} editing={trayEdit} onPick={k => { useSectionsOpen.getState().set('AttachSheet', k, true); setTrayPick(p => (p === k ? null : k)); }}
              onToggle={k => setTrayHidden(h => { const n = toggled(h, k); saveHidden(trayAcct, n); return n; })} onEdit={() => setTrayEdit(e => !e)} /> : null}
            {secOn('send-as') ? <CollapsibleSection hush screen="AttachSheet" id="send-as" index={4} title={$t("app.chat.screens.Chats.send_as", "Send as")}><View style={s.attach}>
            {composeChips({ sealedOn, once, laterOn, onceOn: viewOnceOn && !c.noViewOnce }).map(([k, l, i]) => <CChip key={k} icon={i as any} label={l} active={mode === k} onPress={() => { setMode(k as any); setAttach(false); }} />)}
            </View></CollapsibleSection> : null}
            {secOn('stickers') && stickersOn ? <CollapsibleSection hush screen="AttachSheet" id="stickers" index={5} title={$t("app.chat.screens.Chats.my_stickers", "My stickers")}>
              {sealedOn ? null : <PhotoStickers onSend={url => { setAttach(false); run(() => chat.send(id, { text: '', kind: 'file', attachment: { url } } as any)); }} />}
              <StickerStudio onSend={x => { setAttach(false); run(() => sendCard(customToken(x))); }} /></CollapsibleSection> : null}
            {secOn('avatar-stickers') && avStickersOn && !sealed ? <CollapsibleSection hush screen="AttachSheet" id="avatar-stickers" index={5} title={$t("app.chat.screens.Chats.avatar_stickers", "My avatar stickers")}>
              <AvatarStickers onSend={url => { setAttach(false); run(() => chat.send(id, { text: '', kind: 'file', attachment: { url } } as any)); }} /></CollapsibleSection> : null}
            {secOn('moji-favs') && mojiFavsOn ? <CollapsibleSection hush screen="AttachSheet" id="moji-favs" index={6} title={$t("app.chat.screens.Chats.favourite_mojis", "Favourite BubbleMojis")}>
              <FavMojis onSend={m => { setAttach(false); run(() => sendCard(stickerToken('bubble', m))); }} onMore={() => { setAttach(false); navigation.navigate('BubbleMojiGallery'); }} /></CollapsibleSection> : null}
            {secOn('date') && notesOn ? <CollapsibleSection hush screen="AttachSheet" id="date" index={7} title={$t("app.chat.screens.Chats.share_a_date", "Share a date")}>
              <EventPick onSend={(at, title) => { setAttach(false); run(() => sendCard(tok.timer(at, title.slice(0, 60)))); }} /></CollapsibleSection> : null}
            {secOn('share') ? <CollapsibleSection hush screen="AttachSheet" id="share" index={1} title={$t("app.chat.screens.Chats.share", "Share")}><View style={s.attach}>
            {cards.placeDrop ? <CChip icon="globe" label={$t("app.chat.screens.Chats.place_drop", "Place Drop")} onPress={sendPlace} /> : null}
            <Text style={[ct.small, { width: '100%' }]}>{$t("app.chat.screens.Chats.place_drop_who", "Place Drop sends your exact place to this chat. Your position goes to your phone maker’s map service to find the place’s name.")}</Text>
            {snapsOn ? <CChip icon="eye" label={$t("app.chat.screens.Chats.zap", "Zap")} onPress={() => { setAttach(false); navigation.navigate('LiveCamera', { convId: id, title: c.title }); }} /> : null}
            {paperOn && !sealed ? <CChip icon="camera" label={$t("app.chat.PaperAndMore.scan", "Scan a paper")} onPress={() => { setAttach(false); setScanOpen(true); }} /> : null}
            {voiceOnceOn && voiceOn && !sealed && !c.noViewOnce && Platform.OS !== 'web' ? <CChip icon="mic" label={playOnce ? $t("app.chat.screens.Chats.voice_once_next", "Next voice message: plays once") : $t("app.chat.screens.Chats.voice_once", "Voice message that plays once")} active={playOnce} onPress={() => setPlayOnce(!playOnce)} /> : null}
            {!sealed && !toApp ? <AskFileChip cid={id} text={txt} close={() => setAttach(false)} sent={() => setTxt('')} show={show} /> : null}
            <CChip icon="user" label={$t("app.chat.screens.Chats.share_a_friend", "Share a friend")} onPress={() => { setAttach(false); setPickContact(true); }} />
            {roundOn && !sealed ? <CChip icon="video" label={$t("app.chat.screens.Chats.round_video", "Round video message")} onPress={() => { setAttach(false); sendRound(); }} /> : null}
            {listenOn && !c.request ? <CChip icon="speaker" label={$t("app.chat.MoreChat.together", "Listen together")} active={songAsk} onPress={() => setSongAsk(!songAsk)} /> : null}
            {songAsk && listenOn ? <View style={{ width: '100%' }}><ListenStart c={c} show={show} onClose={() => { setSongAsk(false); setAttach(false); }} /></View> : null}
            {boardOn && !c.request ? <CChip icon="edit" label={$t('app.chat.Board.title', 'Shared board')} onPress={() => { setAttach(false); navigation.navigate('SharedBoard', { convId: id }); }} /> : null}
            {wayOn && !sealedOn ? <CChip icon="pin" label={$t("app.chat.PlaceAsk.title", "Send a place or a way")} onPress={() => { setAttach(false); setWayAsk(true); }} /> : null}
            {thingsOn && !sealed && !sealedOn && !toApp ? <CChip icon="share" label={$t("app.chat.Things.title", "Send something of mine")} onPress={() => { setAttach(false); setThingAsk(true); }} /> : null}
            {billOn && !toApp ? <CChip icon="copy" label={$t("app.chat.Things.bill", "Send a bill")} onPress={() => { setAttach(false); navigation.navigate('Transactions'); }} /> : null}
            {!c.request && !toApp ? <GoChips people={c.members.length + 1} one={!c.group && c.members.length === 1 ? c.title : null} close={() => setAttach(false)} /> : null}
            {liveHere && !v3 ? <CChip icon="pin" label={$t("app.chat.LiveLocation.chip", "Live location")} onPress={() => { setAttach(false); setLiveAsk(true); }} /> : null}
            {upiOn && !sealed && !c.group && c.members.length === 1 ? <CChip icon="send" label={$t("app.chat.Upi.ask", "Ask for money by UPI")} onPress={() => { setAttach(false); setUpiAsk(true); }} /> : null}
            {!sealed && c.group ? <TableChip onPress={() => { setAttach(false); setTableOpen(true); }} /> : null}
            <CChip icon="qr" label={$t("app.chat.screens.Chats.id_card", "ID Card")} onPress={() => { setAttach(false); const a = useSession.getState(); const me = a.accounts.find(x => x.id === a.activeId); if (me) run(() => sendCard(tok.id(me.handle, me.name))); }} />
            </View></CollapsibleSection> : null}
            {secOn('fun') ? <CollapsibleSection hush screen="AttachSheet" id="fun" index={2} title={$t("app.chat.screens.Chats.fun", "Fun")}><View style={s.attach}>
            {!sealed && silentOn ? <CChip icon="mute" label={silentNext ? $t("app.chat.screens.Chats.silent_next_on", "Silent: next message") : $t("app.chat.screens.Chats.send_next_silently", "Send next message silently")} active={silentNext} onPress={() => { setSilentNext(!silentNext); if (!silentNext) { setUrgentNext(false); show($t("app.chat.screens.Chats.silent_hint", "Delivered as usual, but their phone won't buzz or ring for it.")); } }} /> : null}
            {!sealed && !c.group ? <CChip icon="bell" label={urgentNext ? $t('app.chat.screens.Chats.urgent_next_message', 'Urgent: next message') : $t('app.chat.screens.Chats.mark_next_message_urgent', 'Mark next message urgent')} active={urgentNext} onPress={() => { setUrgentNext(!urgentNext); if (!urgentNext) { setSilentNext(false); } if (!urgentNext) show($t('app.chat.screens.Chats.only_works_if_they_allow_urgen', 'Only works if they allow urgent messages from friends. Up to 3 a day.')); }} /> : null}
            {!sealed ? <CChip icon="fade" label={`Disappears: ${({ 0: 'off', 3600: '1 hour', 86400: '1 day', 604800: '1 week' } as Record<number, string>)[expSec]}`} active={!!expSec}
              onPress={() => { const n = ({ 0: 3600, 3600: 86400, 86400: 604800, 604800: 0 } as Record<number, number>)[expSec]; setExpSec(n); show(n ? $t('app.chat.screens.Chats.your_next_messages_and_files_d', 'Your next messages and files disappear after that time. People could still have saved a copy.') : $t('app.chat.screens.Chats.messages_stay', 'Messages stay')); }} /> : null}
            {cards.mysteryDrop ? <CChip icon="spark" label={$t("app.chat.screens.Chats.mystery_drop", "Mystery Drop")} onPress={() => { setAttach(false); if (!txt.trim()) return show($t('app.chat.screens.Chats.type_the_secret_first_then_tap', 'Type the secret first, then tap Mystery message'), true); run(async () => { const words = await guardWords(txt.trim()); if (words === null) return; await sendCard(tok.mystery(words)); setTxt(''); }); }} /> : null}
            {cards.togetherTimer ? <CChip icon="clock" label={$t("app.chat.screens.Chats.together_timer_1h", "Together Timer · 1h")} onPress={() => { setAttach(false); run(async () => { await sendCard(tok.timer(Date.now() + 3600_000, txt.trim() || 'Starts in')); setTxt(''); }); }} /> : null}
            {chainOn ? <CChip icon="camera" label={$t("app.chat.screens.Chats.photo_chain", "Photo chain")} onPress={() => { setAttach(false); if (!txt.trim()) return show($t("app.chat.screens.Chats.type_the_prompt_first", "Type the prompt first, e.g. show your desk"), true); run(async () => { await call('POST', `/conv/${id}/photo-chain`, { text: txt.trim().slice(0, 200) }); setTxt(''); }); }} /> : null}
            <CChip icon="poll" label={$t("app.chat.screens.Chats.decision_tap", "Decision Tap")} onPress={() => { setAttach(false); if (!txt.trim()) return show($t('app.chat.screens.Chats.type_the_question_first', 'Type the question first'), true); run(async () => { await chat.send(id, { text: txt.trim(), kind: 'poll', poll: { q: txt.trim(), options: ['Yes', 'No'] } }); setTxt(''); }); }} />
            <EngineTray convId={id} onSend={words => { setAttach(false); run(() => sendCard(words)); }} onOpen={(route, p) => { setAttach(false); navigation.navigate(route, p); }} />
            </View></CollapsibleSection> : null}
            {secOn('later') && !laterShut ? <CollapsibleSection hush screen="AttachSheet" id="later" index={3} title={$t("app.chat.screens.Chats.future_drop", "Future Drop")}><View style={s.attach}>
            {[['Tonight 9pm', () => { const d = new Date(); d.setHours(21, 0, 0, 0); return d.getTime() > Date.now() ? d.getTime() : d.getTime() + 86400_000; }], ['Tomorrow 9am', () => { const d = new Date(); d.setDate(d.getDate() + 1); d.setHours(9, 0, 0, 0); return d.getTime(); }], ['In a week', () => Date.now() + 7 * 86400_000]].map(([l, f]: any) => <CChip key={l} icon="clock" label={`Send Later · ${l}`} onPress={() => { setAttach(false); if (!txt.trim()) return show($t('app.chat.screens.Chats.type_the_message_first', 'Type the message first'), true); run(async () => { const words = await guardWords(txt.trim()); if (words === null) return; await sendText(words, { sendAt: f() }); setTxt(''); show(`Scheduled · ${l}`); }); }} />)}
            </View></CollapsibleSection> : null}
            {secOn('media') ? <CollapsibleSection hush screen="AttachSheet" id="media" index={0} title={$t("app.chat.screens.Chats.photos_gifs_files", "Photos, GIFs & files")}><View style={s.attach}>
            {gifOn && !sealedOn ? <CChip icon="spark" label={$t("app.chat.screens.Chats.gif", "GIF")} onPress={() => { setAttach(false); setGifOpen(true); }} /> : null}
            {gamesOnNow ? <CChip icon="spark" label={$t("app.chat.screens.Chats.games", "Games")} onPress={() => { setAttach(false); navigation.navigate('ChatGamesList', { convId: c.id }); }} /> : null}
            {mediaOn && onceNoMedia ? <Text style={ct.small}>{$t('app.chat.screens.Chats.once_words_only', 'In this Sealed chat, view-once is for words only, so photos and videos are hidden.')}</Text> : null}
            {mediaOn && !onceNoMedia && !mediaShut ? <CChip icon="camera" label={$t("app.chat.screens.Chats.gallery_up_to_10", "Gallery · up to 10")} onPress={() => sendMedia('gallery')} /> : null}
            {mediaOn && !onceNoMedia && !mediaShut && Platform.OS !== 'web' ? <CChip icon="edit" label={$t("app.chat.screens.Chats.photo_crop_first", "Photo · crop first")} onPress={() => sendMedia('gallery', 'images', true)} /> : null}
            {mediaOn && !onceNoMedia && !mediaShut && Platform.OS !== 'web' ? <CChip icon="camera" label={$t("app.chat.screens.Chats.camera_photo", "Camera · photo")} onPress={() => sendMedia('camera', 'images')} /> : null}
            {mediaOn && !onceNoMedia && !mediaShut && Platform.OS !== 'web' ? <CChip icon="video" label={$t("app.chat.screens.Chats.camera_video_60_s", "Camera · video (60 s)")} onPress={() => sendMedia('camera', 'videos')} /> : null}
            {noFwdOn && !sealed ? <CChip icon="lock" active={noFwd} label={$t("app.chat.screens.Chats.no_forward", "Don’t let others forward")} onPress={() => setNoFwd(v => !v)} /> : null}
            {multiOn && !sealed && !filesShut ? <CChip icon="clip" label={$t("app.chat.screens.Chats.multi_files", "Several files · up to {n}").replace('{n}', String(multiCap))} onPress={pickFiles} /> : null}
            {multiOn && mediaOn && !sealMedia && !mediaShut && !onceNoMedia ? <CChip icon="camera" label={original ? $t("app.chat.screens.Chats.original_on", "Original quality: on") : $t("app.chat.screens.Chats.original_off", "Original quality: off")} active={original} onPress={() => setOriginal(x => !x)} /> : null}
            {mediaShut ? null : <CChip icon="clip" label={`File (up to ${sizeLabel(fileMB * 1048576)})`} onPress={async () => { setAttach(false); const r = await (opening(), DocumentPicker).getDocumentAsync({ copyToCacheDirectory: true, multiple: false }); const a = !r.canceled ? r.assets[0] : null; if (!a) return; const no = pickProblem(a.name); if (no) return show(no, true); if ((a.size ?? 0) > fileMB * 1048576) return show(`Files can be up to ${fileMB} MB`, true); run(async () => {
              if (sealMedia) { if (!(await okToUploadNow(a.size ?? 0, 'hush'))) return; return sendSealedFile({ uri: a.uri, name: a.name, mime: a.mimeType ?? 'application/octet-stream', size: a.size ?? 0, kind: 'paper' }); }   // sealed on this phone, or refused with a reason; never sent open by itself
              await chat.send(id, { text: a.name, kind: 'file', replyTo: reply?.id, ...(noFwdOn && noFwd ? { noForward: true } : {}) } as any, { uri: a.uri, name: a.name, mime: a.mimeType ?? 'application/octet-stream', size: a.size ?? 0 }); setReply(null); show(netOn ? $t('app.chat.screens.Chats.uploading_you_can_keep_chattin', 'Uploading — you can keep chatting') : $t('app.chat.screens.Chats.saved_offline_sends_when_you_r', 'Saved offline — sends when you reconnect')); }); }} />}
            </View></CollapsibleSection> : null}
          </View>) : null}</Mo>
        <Text style={[ct.small, { textAlign: 'center', marginBottom: S.xs }, skySt && { color: skySt.c.inkSoft }]}>{toApp ? '' : chatWords(said)}</Text>
        <TeamInboxBar convId={id} stamp={c.e2ee} />
        {toApp || c.group || c.self ? null : <ScamWarn msgs={msgs as any} peer={c.members[0]?.id} onShow={show} />}
        {toApp ? null : <BizBar convId={id} group={c.group} draft={txt} setDraft={setTxt} navigation={navigation} />}
        {!toApp && c.group && !c.request && mode === 'text' && !editing ? <GroupHelp msgs={msgs as any} people={c.memberCount ?? c.members.length + 1} nameOf={named} txt={txt} setTxt={setTxt} navigation={navigation} onReply={(mid, words) => { setReply(msgs.find(m => m.id === mid) ?? null); setTxt(words); }} /> : null}
        {toApp || c.group || c.self || c.request ? null : <ChatHelp c={c} msgs={msgs as any} txt={txt} setTxt={setTxt} sealed={sealed} plain={mode === 'text' && !editing} expSec={expSec} setExpSec={setExpSec} show={show} navigation={navigation}
          later={laterOn && !sealed ? at => { const said = txt.trim(); if (said) run(async () => { await sendText(said, { replyTo: reply?.id, sendAt: at }); setTxt(''); setReply(null); }, $t('app.handy.live.waits', 'It goes out by itself then')); } : null} />}
        {v3 && newDevs.length ? <View style={{ backgroundColor: CC.sunSoft, borderRadius: 12, padding: vsp(10), marginBottom: 6 }} accessibilityRole="alert">
          <Text style={{ fontWeight: '700', color: INK_ON_LIGHT }}>{newDevs.some(d => d.joined) ? $t("app.chat.screens.Chats.new_member_check", "Someone was added to this chat. Approve them only if you want them to read what you send from now on.") : $t("app.chat.screens.Chats.new_device_check", "Someone in this chat has a new device. Check it before sending.")}</Text>
          {newDevs.map(d => <View key={d.userId + d.deviceId} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, marginTop: 6 }}>
            <Text style={{ flex: 1, color: INK_ON_LIGHT }} numberOfLines={2}>{d.joined ? d.name || 'Someone' : `${d.name || d.deviceId} · ${(d.key ?? '').replace(/[^A-Za-z0-9]/g, '').slice(0, 24).match(/.{1,4}/g)?.join(' ') ?? ''}`}</Text>
            <Pressable accessibilityRole="button" onPress={() => decideDevice(d.userId, d.deviceId, true).then(() => setNewDevs(x => x.filter(y => y !== d)))} style={{ minHeight: 44, justifyContent: 'center', paddingHorizontal: S.sm }}><Text style={{ color: CC.teal, fontWeight: '700' }}>{$t("app.chat.screens.Chats.approve", "Approve")}</Text></Pressable>
            <Pressable accessibilityRole="button" onPress={() => decideDevice(d.userId, d.deviceId, false).then(() => setNewDevs(x => x.filter(y => y !== d)))} style={{ minHeight: 44, justifyContent: 'center', paddingHorizontal: S.sm }}><Text style={{ color: CC.coral, fontWeight: '700' }}>{$t("app.chat.screens.Chats.block", "Block")}</Text></Pressable>
          </View>)}</View> : null}
        <PrivateNote c={c} />{toApp ? null : <ListenBar c={c} show={show} />}
        {toApp ? null : <DuetAsk c={c} post={sendCard} />}
        {voice.on && hands && voiceOnceOn && !sealed && !c.noViewOnce ? <PlayOnceRow value={playOnce} onChange={setPlayOnce} /> : null}
        {ownRoom && !toApp && !txt && !attach ? <TalkTogether msgs={msgs} onOpen={() => navigation.navigate('ChatMedia', { id, title: c.title })} /> : null}
        {!toApp && !voice.on && mode !== 'poll' && hasMoodToken(txt) ? <MojiPreview text={txt} side="hush" /> : null}
        {!toApp && !voice.on && (mode === 'text' || mode === 'later') && !editing && !priv && txt.trim() && !txt.trim().startsWith('/') ? <EffectBar value={fx} onChange={setFx} sealed={sealed} room={c.roomMood} sample={txt} /> : null}
        {toApp ? <CCard style={{ alignItems: 'center', gap: S.sm }}><ChatIcon name="lock" size={24} color={CC.teal} /><Text style={ct.h3}>{$t('app.chat.webKeys.title', 'Open this chat in the app')}</Text><Text style={[ct.small, { textAlign: 'center' }]}>{$t('app.chat.webKeys.why', 'This chat is end-to-end encrypted, and this browser can’t keep its key safely. Use the LoopVib app on your phone to read and write here.')}</Text></CCard> : voice.on && hands ? (      // tapped, not held: two plain buttons, no gesture needed
          <View style={[s.composer, { alignItems: 'center', gap: S.sm }]} accessibilityLiveRegion="polite">
            <Pressable accessibilityRole="button" onPress={() => { voice.stop(false); show($t("app.chat.screens.Chats.voice_dropped", "Voice note deleted")); }} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }} accessibilityLabel={$t("app.chat.screens.Chats.voice_delete", "Delete voice note")}><ChatIcon name="trash" size={22} color={CC.coral} /></Pressable>
            <Ev motionKey="hush.voice_record" kind="pop" style={{ flex: 1 }}><Text style={{ fontWeight: '700', color: CC.ink }}>{$t("app.chat.screens.Chats.recording", "Recording")} {Math.floor(recSec / 60)}:{String(recSec % 60).padStart(2, '0')}</Text></Ev>
            <Pressable accessibilityRole="button" onPress={() => voice.stop(true)} accessibilityLabel={$t("app.chat.screens.Chats.voice_send", "Send voice note")}><LinearGradient colors={theme} style={s.send}><ChatIcon name="send" size={20} color="#fff" fill="rgba(255,255,255,.3)" /></LinearGradient></Pressable>
          </View>) :
        <Ev motionKey="hush.draft_restored" kind="rise" when={draftBack > 0} trigger={draftBack} style={[s.composer, roomGlass && { backgroundColor: roomGlass.glass!.fillStrong, borderColor: roomGlass.glass!.line }, typing && { backgroundColor: typing.bar, borderColor: typing.bar }]}>
          <Pressable accessibilityRole="button" onPress={() => setAttach(!attach)} style={s.round} accessibilityLabel={$t("app.chat.screens.Chats.attach", "Attach")}><ChatIcon name="plus" size={20} color={CC.ink} /></Pressable>
          {txt.length > 3500 ? <Text style={{ position: 'absolute', right: 70, top: -18, fontSize: vfs(11), fontWeight: '700', color: txt.length > 4000 ? CC.coral : CC.inkSoft }} accessibilityLiveRegion="polite">{$t('app.chat.screens.Chats.n_left', '{n} left').replace('{n}', () => String(4000 - txt.length))}</Text> : null}
          {mode !== 'poll' ? <TextInput {...quietKeys} value={toBox(txt)} {...(loopWorn() && Platform.OS === 'web' ? { rows: 1 } : null)} autoFocus={simple && route?.params?.write === true /* straight from New chat: start typing */} onChangeText={v => onType(fromBox(v))} onSelectionChange={mf.onSelectionChange} onFocus={() => mf.setOpen(false)} keyboardAppearance={keyboardLook('chat')} placeholder={voice.on ? (simple ? $t("app.chat.screens.Chats.slide_to_delete", "Slide left to delete") : 'Recording… release to send') : c.request && msgs.some(m => m.from === 'me') ? 'Waiting for them to accept…' : ownRoom ? (c.group ? $t('app.components.OwnLook.write_group', 'Write to everyone') : $t('app.components.OwnLook.write_to', 'Write to {name}').replace('{name}', c.title.split(' ')[0])) : 'Message'} placeholderTextColor={typing?.ink ?? CC.inkSoft} style={[s.input, { fontSize: vfs(15) * fs }, typing && { color: typing.ink }, loopWorn() && Platform.OS === 'web' && { fieldSizing: 'content', minHeight: 46, height: 'auto' } as any, { outlineStyle: 'none' } as any /* web: the cursor shows focus; no hard box inside the pill */]} multiline={!hp.enterToSend} onContentSizeChange={e => { const h = Math.round(e.nativeEvent.contentSize.height); if (growOn && boxH.current && h !== boxH.current) LayoutAnimation.configureNext(LayoutAnimation.create(DUR.base, 'easeInEaseOut', 'opacity')); boxH.current = h; }} returnKeyType={hp.enterToSend ? 'send' : 'default'} blurOnSubmit={false} onKeyPress={deskEnter(() => { if (txt.trim()) send(); })} onSubmitEditing={hp.enterToSend ? () => { if (txt.trim()) send(); } : undefined} accessibilityLabel={$t("app.chat.screens.Chats.message", "Message")} /> : <View style={{ flex: 1 }} />}
          {mode !== 'poll' ? <MojiKeyButton f={mf} /> : null}
          {simple && !txt && mode === 'text' && !editing && mediaOn && !onceNoMedia && !mediaShut && Platform.OS !== 'web' ? <Pressable accessibilityRole="button" onPress={() => sendMedia('camera')} style={s.round} accessibilityLabel={$t("app.chat.screens.Chats.camera", "Camera")}><ChatIcon name="camera" size={20} color={CC.ink} /></Pressable> : null}
          {!simple && copyOn && !txt ? <Pressable accessibilityRole="button" onPress={() => Clipboard.getStringAsync().then(t => t && setTxt(t.slice(0, 4000)))} style={s.round} accessibilityLabel={$t("app.chat.screens.Chats.paste", "Paste")}><ChatIcon name="clip" size={18} color={CC.ink} /></Pressable> : null}
          {!simple && polishOn && txt.trim().length > 3 ? <Pressable accessibilityRole="button" onPress={() => { const p = polish(txt); if (!p.changes) show($t('app.chat.screens.Chats.looks_good_already', 'Looks good already')); else { setTxt(p.text); show(`Polished · ${p.changes} fix${p.changes > 1 ? 'es' : ''}`); } }} style={s.round} accessibilityLabel={$t("app.chat.screens.Chats.quick_polish", "Quick Polish")}><ChatIcon name="spark" size={18} color={CC.teal} /></Pressable> : null}
          <Pressable {...hover('send', moodRoom)} onPress={txt.trim() || mode === 'poll' || !voiceOn ? send : simple && canVoice ? () => { setHands(true); record(true); } : () => (!sealMedia && shutBefore(c, 'voice') ? show(sealedWhy, true) : show($t('app.chat.screens.Chats.hold_to_record_a_voice_note', 'Hold to record a voice note')))} onLongPress={canVoice ? () => { held.current = true; setHands(false); record(); } : undefined} onPressOut={() => { micAt.current = null; if (held.current) { held.current = false; voice.stop(true); } }}
            pressRetentionOffset={simple ? { left: 400, right: 40, top: 120, bottom: 60 } : undefined} onTouchStart={simple ? e => { micAt.current = e.nativeEvent.pageX; } : undefined}
            onTouchMove={simple ? e => { if (voice.on && !hands && micAt.current !== null && cancels(micAt.current, e.nativeEvent.pageX)) { micAt.current = null; voice.stop(false); show($t("app.chat.screens.Chats.voice_dropped", "Voice note deleted")); } } : undefined} delayLongPress={250} accessibilityLabel={txt.trim() ? 'Send' : 'Send or hold for voice note'} accessibilityRole="button"><LinearGradient colors={voice.on ? ['#E5484D', '#E5484D'] as any : theme} style={s.send}><Mo motionKey="hush.r72_hush_messages_send_button_morph" trigger={!!txt.trim()}><ChatIcon name={txt.trim() || mode === 'poll' ? 'send' : 'mic'} size={20} color="#fff" fill="rgba(255,255,255,.3)" /></Mo></LinearGradient></Pressable>
        </Ev>}
        {ownRoom && !toApp && !voice.on && !txt && !attach && mode === 'text' && !editing ? <TalkWays photo={mediaOn && !onceNoMedia && !mediaShut ? () => sendMedia('gallery') : undefined} voice={canVoice ? () => { setHands(true); record(true); } : undefined}
          place={cards.placeDrop ? sendPlace : undefined} money={upiOn && !sealed && !c.group && c.members.length === 1 ? () => setUpiAsk(true) : undefined} /> : null}
      </View>
      {mode !== 'poll' ? <MojiKeyboard f={mf} hush /> : null}
      <FxRain />
      {shield ? <Fx on={moBlock} kind="stamp" style={{ position: 'absolute', top: 110, alignSelf: 'center' }}><ChatIcon name="shield" size={34} color={CC.teal} /></Fx> : null}{keyTurn ? <Fx on={moKey} kind="spin" trigger={keyTurn} style={{ position: 'absolute', top: 110, alignSelf: 'center' }}><ChatIcon name="key" size={30} color={CC.coral} /></Fx> : null}{toast}{viewer.viewer}
    </KeyboardAvoidingView>
  );
}
export const ChatRoom = withVault('ChatRoom', withParams(ChatRoomScreen, [], 'Chat', (p: any) => !!(p.route?.params?.id ?? p.route?.params?.convId ?? p.route?.params?.cid)));
/** The ChatRoom page itself: on a computer a chat opened from a link or a notification also sits beside the list (webDesk, OFF). */
export function ChatRoomPage(props: any) {
  return useDesk() && props.route?.params?.id ? <DeskChats navigation={props.navigation} List={ChatListInner} Room={ChatRoom} New={NewChat} first={props.route.params} /> : <ChatRoom {...props} />;
}
function useKeyboardOpen() {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    const a = Keyboard.addListener(Platform.OS === 'ios' ? 'keyboardWillShow' : 'keyboardDidShow', () => setOpen(true));
    const b = Keyboard.addListener(Platform.OS === 'ios' ? 'keyboardWillHide' : 'keyboardDidHide', () => setOpen(false));
    return () => { a.remove(); b.remove(); };
  }, []);
  return open;
}
/** Messages drawn when a chat opens, and then in each step until all that are loaded are there. */
const FIRST_ROWS = 25;
// Hush blinked on phones right after a long chat was opened (owner, 27 Dec): each 25 older messages put in above pushed the page down and it was moved back a moment later.
// The phone's own list keeps the spot in the same drawing, so nothing moves. The web draws all at once and needs neither.
const HOLDS_ITSELF = Platform.OS !== 'web', KEEP_SPOT = { minIndexForVisible: 0 };
const dateOf = (text: string) => { const k = parseToken(text); return k?.t === 'timer' ? { at: k.at, title: k.label } : null; };
/** Sent in the last few seconds: a chat that opens with old files moves nothing. */
const justNow = (at: number) => Date.now() - at < 5000;
// M22 albums: the batch's messages share ref {type:'album', id}; the first one draws the grid, the rest are folded into it.
function AlbumGrid({ msgs, me, onOpen, onLong }: { msgs: any[]; me: boolean; onOpen: (m: any) => void; onLong: (m: any) => void }) {
  const [tapped, setTapped] = useState({ id: '', n: 0 }); const shown = msgs.slice(0, 4), more = msgs.length - shown.length, cap = msgs.find(x => x.text)?.text;
  return <View style={{ alignSelf: me ? 'flex-end' : 'flex-start', width: 232, maxWidth: '100%', marginVertical: S.xs, marginHorizontal: S.md }} accessibilityLabel={$t("app.chat.screens.Chats.album_of_n", "Album, {n} items").replace('{n}', String(msgs.length))}>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, borderRadius: R.md, overflow: 'hidden' }}>
      {shown.map((x, k) => <Pressable key={x.id} accessibilityRole="imagebutton" onPressIn={() => setTapped(t => ({ id: x.id, n: t.n + 1 })) /* at the touch: the viewer opens over it on release */} onPress={() => onOpen(x)} onLongPress={() => onLong(x)} style={{ width: shown.length === 1 ? 232 : 114, height: shown.length <= 2 ? 160 : 114 }}>
        <Ev motionKey="hush.album_open" kind="pop" when={tapped.id === x.id} trigger={tapped.id === x.id ? tapped.n : 0} style={{ flex: 1 }}>{x.attachment?.url ? <SmallPic uri={x.attachment.thumb ?? x.attachment.url} side={130} style={{ width: '100%', height: '100%' }} /> : <View style={{ flex: 1, backgroundColor: CC.surface }} />}</Ev>
        {k === 3 && more > 0 ? <View style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, backgroundColor: 'rgba(0,0,0,0.45)', alignItems: 'center', justifyContent: 'center' }}><Text style={{ color: '#fff', fontSize: vfs(22), fontWeight: '700' }}>+{more}</Text></View> : null}
      </Pressable>)}
    </View>
    {cap ? <Text style={{ color: CC.ink, marginTop: S.xs }}>{cap}</Text> : null}
  </View>;
}

// L1270: under a photo-chain prompt: reply with a photo, and the chain's photos (server keeps only what this reader may see).
function ChainBar({ convId, msgId, me, onReply, onOpen }: { convId: string; msgId: string; me: boolean; onReply: () => void; onOpen: (uri: string) => void }) {
  const [photos, setPhotos] = useState<any[] | null>(null), [no, setNo] = useState('');
  const load = () => { setNo(''); call<any[]>('GET', `/conv/${convId}/photo-chain/${msgId}`).then(r => setPhotos(r.filter(x => x.attachment?.url))).catch((e: any) => setNo(e?.message || $t('app.ux6.load_failed', "Couldn't load this. Try again."))); };      // "See the chain" tries again
  return <View style={{ alignSelf: me ? 'flex-end' : 'flex-start', marginTop: S.xs, marginHorizontal: S.md, gap: 6 }}>
    <View style={{ flexDirection: 'row', gap: S.sm }}>
      <Pressable hitSlop={{ top: 7, bottom: 7, left: 4, right: 4 }} accessibilityRole="button" onPress={onReply} style={{ flexDirection: 'row', alignItems: 'center', gap: 6, paddingHorizontal: S.md, paddingVertical: vsp(6), borderRadius: R.pill, backgroundColor: CC.surface }}><ChatIcon name="camera" size={14} color={CC.ink} /><Text style={{ color: CC.ink, fontWeight: '600', fontSize: vfs(13) }}>{$t("app.chat.screens.Chats.reply_with_a_photo", "Reply with a photo")}</Text></Pressable>
      <Pressable hitSlop={{ top: 7, bottom: 7, left: 4, right: 4 }} accessibilityRole="button" onPress={load} style={{ paddingHorizontal: S.md, paddingVertical: vsp(6), borderRadius: R.pill, backgroundColor: CC.surface }}><Text style={{ color: CC.ink, fontSize: vfs(13) }}>{$t("app.chat.screens.Chats.see_the_chain", "See the chain")}</Text></Pressable>
    </View>
    {no ? <Text accessibilityRole="alert" style={{ color: CC.inkSoft, fontSize: vfs(12) }}>{no}</Text> : photos ? (photos.length ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6 }}>{photos.map(p => <Pressable key={p.id} accessibilityRole="imagebutton" accessibilityLabel={$t("app.chat.screens.Chats.chain_photo", "Chain photo")} onPress={() => onOpen(p.attachment.url)}><Image source={{ uri: p.attachment.url }} style={{ width: 64, height: 64, borderRadius: R.sm }} /></Pressable>)}</ScrollView>
      : <Text style={{ color: CC.inkSoft, fontSize: vfs(12) }}>{$t("app.chat.screens.Chats.no_photos_yet", "No photos yet. Be the first.")}</Text>) : null}
  </View>;
}

// grouped runs (chatLayoutV2): the same sender within 5 minutes and the same day reads as one block
const near5 = (a?: any, b?: any) => !!a && !!b && a.from === b.from && Math.abs(b.at - a.at) < 300_000 && new Date(a.at).toDateString() === new Date(b.at).toDateString();
const clock = clockTime;   // the day is on the chip above
// dark mode: Skyline's gradient is pale there, so white text needs a deeper fill (vibeloop2 check: contrast)
const DEEP_SENT = ['#3346D6', '#6236C9'];
/** Owner 15 Dec ("go your recommend"): a photo or video I send sits on a calm dark card, not the purple text colour, so pictures and words look different (chatMediaCard, OFF). */
const MEDIA_CARD = ['#1B2233', '#1B2233'];
const sameDaySender = (a?: any, b?: any) => !!a && !!b && a.from === b.from && new Date(a.at).toDateString() === new Date(b.at).toDateString();   // the name shows once per run of one sender
function runOf(list: any[], i: number): 'solo' | 'first' | 'mid' | 'last' { const p = near5(list[i - 1], list[i]), n = near5(list[i], list[i + 1]); return p ? (n ? 'mid' : 'last') : n ? 'first' : 'solo'; }
/** The whole chat as a text file: every message, opened on this phone, marking nothing read (the backup's own reader). View-once ones stay out. */
async function exportChat(c: Conv): Promise<boolean> {
  const d = await collect([c]); const x = d.convs[0]; if (!x || d.missed) throw new Error('The whole chat could not be read. Check your connection and try again.');
  return saveText(x.messages.map(m => `[${dateTime(m.at, { day: 'numeric', month: 'numeric', year: 'numeric', hour: 'numeric', minute: '2-digit', second: '2-digit' })}] ${m.from === 'me' ? 'Me' : m.from}: ${m.text}`).join('\n'), `loopvib-chat-${asFileName(x.title)}`, 'txt');
}
/** What happened in a group ("Priya joined"): a quiet line in the middle, never a message somebody seems to have typed. */
const SystemLine = ({ text, word }: { text: string; word?: object }) => <Text style={[{ alignSelf: 'center', textAlign: 'center', color: CC.inkSoft, fontSize: vfs(12), marginVertical: S.sm, paddingHorizontal: S.lg }, word]}>{text}</Text>;
function Bubble({ show, vanish, sky2, nameOf, peer, run, mood, m, me, theme, name, onLong, onVote, onOpen, onRef, onId, onSnap, onMedia, onSealedOpen, onBroken, fs = 1, hold, onLoadMedia, onTap }: any) {
  const ownMark = useHushPrefs(x => x.prefs.marks), marks0 = markStyle(useConfig(x => x.cfg.features as any), ownMark), marks = loopWorn() && marks0 === 'ticks' && ownMark !== 'ticks' ? 'loop' : marks0;      // LoopVib look: its ring, unless this person chose ticks
  const cleanMedia = useConfig(x => (x.cfg.features as any).chatMediaCard === true) && m.kind === 'file' && !!m.attachment && isMediaAtt(m.attachment);
  const whoOn = useConfig(x => (x.cfg.features as any).chatWhoReacted === true); const [who, setWho] = useState(false);   // owner 15 Dec: tap the reactions to see who reacted (OFF)   // owner 15 Dec: round status marks (msgMarks, OFF)
  const s = useStyles(make_s, 'chat.Chats.s'); const skyH = useSkyline('hush'); const skyC = skyH?.c; const skyG = skyC?.gradient; const skyGl = skyH?.glass ?? null;   // Skyline: the share card takes the brand gradient (no olive)
  const msg: Msg = m;
  // owner 12 Dec chat layout (features.chatLayoutV2, OFF): time and ticks inside the bubble, grouped runs, the request wait under the bubble
  const v2 = useConfig(x => (x.cfg.features as any).chatLayoutV2 === true) || loopWorn(); const waitReq = /waiting for them to accept/i.test(msg.failed ?? '');   // vl5 audit #2: both layouts show the same notice
  const selfieRound = useConfig(x => (x.cfg.features as any).reactionSelfie === true) && msg.selfie === true;   // L1284: OFF, it is a photo reply as before
  const payNow = usePayShown('shop'); const bizNav = useNavigation<any>(); const payRef = (msg.ref as any)?.payRequest as { id: string; amount: number; status?: string } | undefined; const shopRef = (msg.ref as any)?.catalogue as { shop: string; title: string; price: number; ask?: boolean } | undefined; const inShop: unknown = msg.ref; const shopCard = isShopCard(inShop) ? inShop : undefined;   // shopInHush: products to swipe, or the live order card   // R163: a shop's item card in a chat
  // catalogued motion places (owner-approved 28 Nov): each one switchable by admin and off under Reduce Motion
  const moSend = useMotion('hush.send_message'); const moReact = useMotion('hush.reactions'); const moStar = useMotion('hush.star_message'); const moRead = useMotion('hush.delivered_read'); const moPoll = useMotion('hush.poll_in_chat');
  const said = (msg.enc ? msg.plain : msg.text) ?? '';   // cards and stickers look the same when the message came encrypted
  const wasThere = useRef(!msg.deleted);      // it was read here before it was unsent: only then does the note move
  const body0 = msg.deleted ? <Ev motionKey="hush.delete_for_all" kind="drop" when={wasThere.current}><Text style={{ fontStyle: 'italic', color: me ? 'rgba(255,255,255,.8)' : CC.inkSoft }}>{$t("app.chat.screens.Chats.message_unsent", "Message unsent")}</Text></Ev>
    : msg.kind === 'poll' && msg.poll ? (
      <View style={{ minWidth: 220 }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6, marginBottom: 6 }}><Ev motionKey="hush.decision_tap" kind="stamp" trigger={msg.poll.myVote}><ChatIcon name="poll" size={16} color={me ? '#fff' : CC.teal} /></Ev><Text style={{ fontWeight: '700', color: me ? '#fff' : CC.ink }}>{msg.poll.q}</Text></View>
        <TwoSides poll={msg.poll} onVote={onVote}>{msg.poll.options.map((o, i) => { const tot = msg.poll!.options.reduce((a, x) => a + x.votes, 0) || 1; return (
          <Pressable accessibilityRole="button" key={i} onPress={() => onVote(i)} style={[s.pollOpt, loopWorn() && !me && skyC && { backgroundColor: skyC.surface2 }, msg.poll!.myVote === i && s.pollMine]} accessibilityState={{ selected: msg.poll!.myVote === i }} accessibilityLabel={`Vote ${o.text}, ${o.votes}`}>
            <View style={[s.pollFill, { width: `${(o.votes / tot) * 100}%` }, skyC && /^#[0-9a-f]{6}$/i.test(skyC.accent) ? { backgroundColor: skyC.accent + '33' } : null]} />{/* no green under Skyline: the Hush accent at 20 % */}
            {msg.poll!.myVote === i ? <ChatIcon name="check" size={14} color={CC.teal} /> : null}{o.pic ? <PollPic url={o.pic} label={o.text} /> : null}<Text style={{ fontWeight: '700', flex: 1, color: CC.ink, marginLeft: o.pic ? 10 : 0 }}>{o.text}{quizWord(msg.poll!, i)}</Text><Fx on={moPoll} kind="pop" changesOnly trigger={o.votes}><Text style={{ fontWeight: '700', color: CC.ink }}>{o.votes}{o.votes ? ` · ${Math.round((o.votes / tot) * 100)}%` : ''}</Text></Fx>
          </Pressable>); })}</TwoSides>
        <QuizSays poll={msg.poll} mine={me} ink={me ? '#fff' : CC.ink} />
      </View>)
    : (msg.ref as any)?.quote?.id ? <QuoteCard id={(msg.ref as any).quote.id} me={me} text={msg.text} ink={me ? '#fff' : CC.ink} soft={me ? 'rgba(255,255,255,.8)' : CC.inkSoft} accent={me ? '#fff' : CC.aqua} />
    : payRef ? (
      <View style={{ gap: S.xs, minWidth: 180 }}><Text style={[{ fontWeight: '700', color: me ? '#fff' : CC.ink }, loopWorn() && { fontSize: vfs(32), lineHeight: vfs(38) }]}>{rupees(payRef.amount)}</Text>
        {payRef.status === 'paid' ? <Text style={{ color: me ? '#fff' : CC.aqua, fontWeight: '700' }}>{$t('app.chat.BizShop.paid', 'Paid')}</Text>
          : !me && payNow ? <Pressable hitSlop={{ top: 13, bottom: 13, left: 12, right: 12 }} accessibilityRole="button" onPress={() => checkout(`/pay-requests/${payRef.id}/pay`, {}, (m: string) => m && undefined)}><Text style={{ fontWeight: '700', color: CC.aqua }}>{payTitle(rupees(payRef.amount))}</Text></Pressable> : null}
        <Text style={{ fontSize: vfs(11), color: me ? 'rgba(255,255,255,.8)' : CC.inkSoft }}>{said}</Text></View>)
    : shopCard?.k === 'order' ? <ShopOrderCard d={shopCard} convId={msg.convId} show={show ?? (() => {})} />
    : shopCard ? <ShopCards cards={shopCard} convId={msg.convId} show={show ?? (() => {})} />
    : shopRef ? (
      <Pressable onPress={() => bizNav.navigate('BizShop', { id: shopRef.shop })} accessibilityRole="button" accessibilityLabel={`${shopRef.title}, ${$t('app.chat.BizShop.open_shop', 'Open shop')}`} style={{ gap: S.xs, minWidth: 180 }}>
        <Text style={{ fontWeight: '700', color: me ? '#fff' : CC.ink }}>{shopRef.title}</Text><Text style={{ color: me ? '#fff' : CC.inkSoft }}>{rupeesOf(shopRef.price) ?? $t('app.chat.BizShop.ask_price', 'Ask for the price')}</Text>{shopRef.ask ? <Text style={{ color: me ? '#fff' : CC.ink }}>{msg.text}</Text> : null}
        <Text style={{ fontWeight: '700', color: me ? '#fff' : CC.aqua }}>{$t('app.chat.BizShop.open_shop', 'Open shop')}</Text></Pressable>)
    : msg.kind === 'viewonce' ? (
      <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} accessibilityRole="button" accessibilityLabel={me ? $t('app.chat.screens.Chats.a11y_once_mine', 'Your view-once message') : $t('app.chat.screens.Chats.a11y_once_open', 'Open the view-once message')} onPress={me ? undefined : onOpen} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><ChatIcon name="eye" size={18} color={me ? '#fff' : CC.aqua} /><Text style={{ flexShrink: 1, fontWeight: '700', color: me ? '#fff' : CC.ink }}>{msg.opened ? $t('app.chat.screens.Chats.once_opened', 'Opened') : me ? ((msg as any).views ? `Viewed ${(msg as any).views}×` : 'View once message') : (msg as any).viewsLeft > 1 ? `Tap to view · ${(msg as any).viewsLeft} views left` : (msg as any).viewUntil ? 'Tap to view · closes soon' : $t('app.chat.screens.Chats.once_tap', 'Tap to view once')}</Text></Pressable>)
    : isThing(msg.ref) ? <ThingCard t={msg.ref} me={me} note={msg.text} onLong={onLong} />      // a booking, order, ride, ticket, event or offer (chatThings), as it stands now
    : (msg.ref as any)?.type === 'callPlan' ? <CallPlanCard msg={msg} me={me} />      // a planned call (callSchedule): the card draws itself
    : msg.kind === 'post' && msg.ref?.type === 'lifereel' ? (
      <Pressable onPress={onRef} style={{ width: 230 }} accessibilityRole="button" accessibilityLabel={`Open ${msg.ref.title}`}>
        <LinearGradient colors={['#CF2F73', '#7B4DFF']} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ borderRadius: R.md, padding: vsp(14), gap: 6 }}>
          <Text style={{ color: 'rgba(255,255,255,.8)', fontWeight: '700', fontSize: vfs(11), letterSpacing: 1 }}>{$t("app.chat.screens.Chats.lifereel", "LIFEREEL")}</Text>
          <Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(16) }} numberOfLines={2}>{msg.ref.title}</Text>
          <View style={{ flexDirection: 'row', gap: 14, marginTop: S.xs }}>{[['Posts', msg.ref.stats?.drops], ['Reactions', msg.ref.stats?.reactions], ['Friends', msg.ref.stats?.friends]].filter(([, n]) => n != null).map(([l, n]) => (
            <View key={l as string}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(18) }}>{num(Number(n), 3)}</Text><Text style={{ color: 'rgba(255,255,255,.8)', fontSize: vfs(11) }}>{l}</Text></View>))}</View>
        </LinearGradient>
        {msg.text ? <Text style={{ color: me ? 'rgba(255,255,255,.85)' : CC.inkSoft, marginTop: 6 }}>{msg.text}</Text> : null}
        <Text style={{ color: me ? '#fff' : CC.teal, fontWeight: '700', marginTop: S.xs, fontSize: vfs(12) }}>{$t("app.chat.screens.Chats.open_lifereel", "Open Yearbook →")}</Text>
      </Pressable>)
    : msg.kind === 'contact' && msg.ref ? (
      <Pressable onPress={() => run(() => chat.newConv([msg.ref!.id]))} accessibilityRole="button" accessibilityLabel={`Contact ${msg.ref!.name}. Tap to message`} style={{ width: 220, flexDirection: 'row', alignItems: 'center', gap: 10 }}>
        <CAvatar name={msg.ref.name ?? ''} size={40} />
        <View style={{ flex: 1 }}><Text style={{ fontWeight: '700', color: me ? '#fff' : CC.ink }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{msg.ref.name}</Text>
          <Text style={{ color: me ? 'rgba(255,255,255,.85)' : CC.inkSoft, fontSize: vfs(12) }} numberOfLines={1}>@{String(msg.ref.handle).replace(/^@/, '')} · Message</Text></View>
      </Pressable>)
    : (msg.kind === 'post' || msg.kind === 'draft') && msg.ref ? (
      <Pressable accessibilityRole="button" onPress={onRef} style={{ width: 220 }}>
        <LinearGradient colors={(skyG as any) ?? [hue(msg.ref.hue, 75, 60), hue(msg.ref.hue + 40, 75, 40)]} style={{ height: 110, borderRadius: 14, padding: vsp(10), justifyContent: 'flex-end' }}>
          <Text style={{ color: '#fff', fontWeight: '700' }}>{msg.kind === 'draft' ? 'DRAFT · feedback wanted' : msg.ref.type === 'mood' ? $t("app.chat.screens.Chats.a_mood", "A Mood") : msg.ref.type === 'profile' ? `@${String(msg.ref.handle ?? '').replace(/^@/, '')}` : msg.ref.type === 'learn' ? $t("app.learn.LearnRoute.title", "Learn Route") : 'From Glow'}</Text></LinearGradient>
        <Text style={{ fontWeight: '700', marginTop: 6, color: me ? '#fff' : CC.ink }} numberOfLines={2}>{msg.ref.title}</Text>
        {msg.text ? <Text style={{ color: me ? 'rgba(255,255,255,.85)' : CC.inkSoft, marginTop: 2 }}>{msg.text}</Text> : null}
        <Text style={{ color: me ? '#fff' : CC.teal, fontWeight: '700', marginTop: S.xs, fontSize: vfs(12) }}>{msg.ref.type === 'mood' ? (msg.ref.gone ? '' : $t("app.chat.screens.Chats.open_mood", "Open the Mood")) : !pageSideOpen('glow') || (msg.ref as any).gone ? '' : msg.ref.type === 'learn' ? $t("app.learn.LearnRoute.open_card", "Open in Learn Route") : $t("app.chat.screens.Chats.open_in_glow", "Open in Glow →")}</Text>
      </Pressable>)
    : msg.kind === 'file' && isPhotoSticker(msg.attachment as any) && msg.attachment?.url && !msg.pending && !hold ? <Pressable onPress={(onTap ? () => onTap(onMedia) : onMedia)} onLongPress={onLong} accessibilityRole="imagebutton" accessibilityLabel={$t("app.screens.SocialMore.sticker", "Photo sticker")}><Image source={{ uri: msg.attachment.url.startsWith('/') ? useSession.getState().apiUrl + msg.attachment.url : msg.attachment.url }} style={{ width: 150, height: 150 }} resizeMode="contain" /></Pressable>
    : msg.kind === 'file' && msg.attachment && isMediaAtt(msg.attachment) ? msg.round && !msg.pending && !hold && mediaKind(msg.attachment) === 'video' ? <RoundVideo att={msg.attachment} onBroken={onBroken} /> : <Ev motionKey="hush.photo_send" kind="rise" when={me && justNow(msg.at)}><ChatMediaBubble round={selfieRound} att={msg.attachment} caption={msg.text && msg.text !== msg.attachment.name ? msg.text : undefined} me={me} pending={msg.pending} progress={msg.progress} failed={waitReq ? undefined : msg.failed} onOpen={(onTap ? () => onTap(onMedia) : onMedia)} hold={hold} onLoad={onLoadMedia} onBroken={onBroken} /></Ev>
    : msg.kind === 'file' ? (
      <DocFile att={msg.attachment} me={me} pending={msg.pending}>
        <Ev motionKey="hush.file_upload" kind="pop" when={me && justNow(msg.at)}><View style={{ width: 40, height: 40, borderRadius: 12, backgroundColor: me ? 'rgba(255,255,255,.18)' : CC.tealSoft, alignItems: 'center', justifyContent: 'center' }}><ChatIcon name="clip" size={20} color={me ? '#fff' : CC.teal} /></View></Ev>
        <View style={{ flex: 1 }}><Text style={{ fontWeight: '700', color: me ? '#fff' : CC.ink }} numberOfLines={1}>{msg.attachment?.name ?? msg.text}</Text><Text style={{ fontSize: vfs(11), color: me ? 'rgba(255,255,255,.8)' : CC.inkSoft }}>{msg.attachment ? sizeLabel(msg.attachment.size ?? 0) : ''}{msg.failed ? ` · ${msg.failed}` : msg.pending ? ' · uploading' : ' · tap to open'}</Text></View>
      </DocFile>)
    : msg.kind === 'voice' && msg.attachment?.url && !msg.pending ? <VoiceBubble id={msg.id} me={me} sec={msg.durationSec ?? undefined} uri={msg.attachment.url.startsWith('/') ? useSession.getState().apiUrl + msg.attachment.url : msg.attachment.url} />
    : msg.kind === 'voice' ? <Text style={{ fontWeight: '700', color: me ? '#fff' : CC.ink }}>{$t('app.chat.screens.Chats.voice_note', 'Voice note')}{msg.failed ? ` · ${msg.failed}` : msg.pending ? ` · ${$t('app.chat.screens.Chats.voice_sending', 'sending…')}` : ''}</Text>
    : msg.kind === 'snap' ? (
      <Pressable accessibilityRole="button" onPress={me ? undefined : onSnap} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }} accessibilityLabel={(msg.ref as any)?.type === 'voiceOnce' ? $t("app.chat.screens.Chats.listen_once", "Listen to the voice message. It plays once") : $t("app.chat.screens.Chats.open_zap", "Open Zap")}>{(msg.ref as any)?.type === 'voiceOnce' ? <ChatIcon name="mic" size={18} color={me ? '#fff' : CC.aqua} /> : <Ev motionKey="hush.moment_sent" kind="rise" when={me && justNow(msg.at)}><Ev motionKey="hush.moment_opened" kind="pop" when={!!msg.opened} trigger={!!msg.opened}><View style={{ width: 14, height: 14, borderRadius: 4, backgroundColor: msg.opened ? 'transparent' : (me ? '#fff' : '#E5484D'), borderWidth: 2, borderColor: me ? '#fff' : '#E5484D' }} /></Ev></Ev>}<Text style={{ flexShrink: 1, fontWeight: '700', color: me ? '#fff' : CC.ink }}>{(msg.ref as any)?.type === 'voiceOnce' ? `${$t('app.chat.screens.Chats.voice_message', 'Voice message')} · ${msg.opened ? $t('app.chat.screens.Chats.played', 'Played') : msg.pending ? $t('app.chat.screens.Chats.sending', 'Sending…') : me ? $t('app.chat.screens.Chats.not_played', 'Not played yet') : $t('app.chat.screens.Chats.plays_once_tap', 'Plays once. Tap to listen')}` : msg.pending ? 'Quick Look · sending' : msg.opened ? 'Quick Look opened' : me ? $t('app.chat.screens.Chats.quick_look_delivered', 'Quick Look delivered') : $t('app.chat.screens.Chats.tap_to_view_quick_look', 'Tap to view Quick Look')}</Text></Pressable>)
    : msg.kind === 'call' ? <Text style={{ fontWeight: '700', color: me ? '#fff' : CC.ink }}>{msg.text}</Text>
    : msg.enc ? <View>{hasLock(msg.enc, msg.plain) ? <Text style={{ fontSize: vfs(10), fontWeight: '700', color: me ? 'rgba(255,255,255,.8)' : CC.teal }}>{$t("app.chat.screens.Chats.end_to_end", "END-TO-END")}</Text> : null}{msg.media?.length ? <SealedBubble files={msg.media} caption={msg.plain || undefined} me={me} onOpen={onSealedOpen} /> : parseSticker(said) ? <ToneMoji id={parseSticker(said)!.id} size={84} /> : parseCustom(said) ? <StickerView s={parseCustom(said)!} /> : parseToken(said) ? <TokenCard tk={parseToken(said)!} me={me} onOpenId={onId} fresh={justNow(msg.at)} convId={msg.convId} /> : <RichText text={msg.plain ?? $t('app.chat.screens.Chats.decrypting', 'Decrypting…')} me={me} onMention={onId} scale={fs} />}{/* an encrypted message is never sent for translation (owner, 4 Dec) */}</View>
    : msg.kind === 'ping' ? <Text style={{ fontWeight: '700', color: me ? '#fff' : CC.ink }}>{msg.text}</Text>
    : msg.ref?.bill || msg.ref?.order ? <View><Text style={{ color: me ? '#fff' : CC.ink }}>{msg.text}</Text><Pressable accessibilityRole="button" onPress={onRef} style={{ minHeight: 44, justifyContent: 'center' }}><Text style={{ color: me ? '#fff' : CC.teal, fontWeight: '700', textDecorationLine: me ? 'underline' : 'none' }}>{msg.ref.order ? $t('app.pay.follow', 'Follow your order') : /^cm(_bill_|b)/.test(msg.id) ? $t('app.pay.open_bill', 'Open the bill') : $t('app.pay.open_payment', 'Open the payment')}</Text></Pressable></View>
    : parseSticker(msg.text) ? <ToneMoji id={parseSticker(msg.text)!.id} size={84} />
    : parseCustom(said) ? <StickerView s={parseCustom(said)!} />
    : parseToken(msg.text) ? <><TokenCard tk={parseToken(msg.text)!} me={me} onOpenId={onId} fresh={justNow(msg.at)} convId={msg.convId} />{dateOf(msg.text) ? <AddToPlans msg={msg} {...dateOf(msg.text)!} /> : null}</>
    : !me && msg.kind === 'text' ? <View><RichText text={msg.text} me={me} onMention={onId} scale={fs} /><MsgTranslate msgId={msg.id} text={msg.text} at={msg.at} /></View>
    : <RichText text={msg.text} me={me} onMention={onId} scale={fs} />;
  const hushedNow = useHushed(msg.effect, msg.id, me);      // chatSendFx hide group: the words stay hidden until opened (never my own)
  const body = msg.effect && !msg.deleted && msg.kind === 'text' ? <FxText fx={msg.effect} id={msg.id} text={said} ink={me ? '#fff' : CC.ink} scale={fs} mine={me}>{body0}</FxText> : body0;      // the veil, or letters while a letter effect plays
  const tick = me && msg.status ? <Fx on={moRead} kind="pop" changesOnly trigger={msg.status}><StatusMark status={msg.status} style={marks} onBubble face={peer} dim={loopWorn() ? '#FFFFFF' : 'rgba(255,255,255,.62)'} read="#5CE1E6" /></Fx> : null;
  const markTone = v2 && me ? '#FFFFFF' : undefined;   // inside the bubble, beside the time
  const starPin = <>{msg.starred ? <Fx on={moStar} kind="pop" changesOnly trigger={msg.starred}><ChatIcon name="star" size={11} color={markTone ?? CC.sun} /></Fx> : null}{msg.pinned ? <ChatIcon name="pin" size={11} color={markTone ?? CC.teal} /> : null}</>;
  // owner 22 Dec: a failed send says so and is tapped to try again; the outbox resends under the same id, so never a second copy
  const gr = msg.ref as any; const quoted = msg.replyTo ?? (gr?.type === 'groupReply' ? { text: `${$t('app.chat.screens.Chats.from_group', 'From {group}').replace('{group}', gr.group ?? '')}: “${gr.text ?? ''}”` } : null);      // replyPrivately: their words from the group
  const translates = useTranslates(msg, !!me);
  const again = v2 && !!msg.pending && !!msg.failed && !waitReq, ownControls = again || translates || hasOwnControls(msg, pressableWords(said)) || !!parseToken(said) || (hushedNow && !msg.deleted && msg.kind === 'text') || !!quoted;      // a quoted reply jumps to its message: its own button
  const metaGo = again ? () => retrySend(msg.id) : v2 && ownControls && onLong ? onLong : undefined;      // the time is the way to the actions when something in the bubble is a button, and to "try again"
  const inMeta = v2 ? <Pressable disabled={!metaGo} onPress={metaGo} hitSlop={8} accessibilityRole={metaGo ? 'button' : undefined} style={{ flexDirection: 'row', alignSelf: 'flex-end', alignItems: 'center', gap: S.xs, marginTop: 2, marginBottom: msg.reactions.length ? 8 : 0 }}>{starPin}<Text style={{ flexShrink: 1, fontSize: vfs(loopWorn() ? 13 : 10), color: me ? loopWorn() ? '#fff' : 'rgba(255,255,255,.9)' : skyC?.inkSoft ?? CC.inkSoft }}>{msg.pending ? (msg.failed ? $t('app.chat.screens.Chats.not_sent_retry', 'Not sent · Tap to try again') : $t('app.chat.screens.Chats.sending', 'Sending…')) : msg.sendAt && msg.sendAt > Date.now() ? `Scheduled ${when(msg.sendAt)}` : clock(msg.at)}{msg.edited ? ' · edited' : ''}</Text>{me && msg.pending && !msg.failed ? <ChatIcon name="clock" size={12} color="rgba(255,255,255,.62)" /> : tick}</Pressable> : null;
  const moodR = useMoodSetOn('hush'); const jump = (x: string) => bizNav.setParams({ at: x, tap: Date.now() });      // chatMoodSet: mood reactions by token; a quote opens its message
  const reacts = (msg.reactions ?? []).reduce<Record<string, number>>((a, r) => { const k = moodR && r.tok ? r.tok : String(r.moji); a[k] = (a[k] || 0) + 1; return a; }, {});
  return (
    <View style={{ alignItems: me ? 'flex-end' : 'flex-start', marginBottom: Object.keys(reacts).length ? (v2 ? 18 : 8) : v2 && (run === 'first' || run === 'mid') ? 2 : 8 }}>
      {name && !(v2 && (run === 'mid' || run === 'last')) ? <Text style={[ct.small, { marginLeft: S.sm, marginBottom: 2 }, sky2?.word]}>{name}</Text> : null}
      {/* something inside is a button: the bubble isn't one then (VoiceOver would hide the inner one); long-press still opens the actions, and so does the time below */}
      {/* the width limit sits here, on the full-width row: inside Mo and Fx it was 82% of the bubble's own content */}
      <Vanishing id={msg.id} expiresAt={msg.expiresAt} vanish={vanish} me={me} from={me ? theme[0] : CC.surface} to={me ? theme[1] : CC.surface} onGone={() => chat.dropGone(msg.convId, msg.id)}><Mo motionKey="hush.r72_hush_messages_send_failed_retry_nudge" trigger={msg.failed}>
      <Fx on={moSend && me && !!msg.pending} kind="rise" trigger={msg.id}>
      <Pressable accessible={!ownControls} tabIndex={ownControls ? -1 : undefined} accessibilityRole={ownControls ? undefined : 'button'} onLongPress={onLong} onPress={onTap ? () => onTap(ownControls ? undefined : onLong) : ownControls ? undefined : onLong} delayLongPress={300} accessibilityHint={ownControls ? undefined : 'Opens message actions'}>
        <SendFx fx={msg.effect} id={msg.id} at={msg.at} text={said}>{me ? <LinearGradient colors={cleanMedia ? MEDIA_CARD : (mood && MOOD_BUBBLES[mood]) || (loopWorn() ? theme : skyG && isDark('chat') ? DEEP_SENT : v2 && skyG ? (skyG as any) : theme)} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={[s.bub, s.mine, bubbleLook(design(), true, isDark('chat')), cleanMedia && { padding: S.xs }]}>{quoted ? <MoodQuote q={quoted} cid={msg.convId} box={[s.quote, loopWorn() ? null : { borderLeftColor: '#fff', backgroundColor: 'rgba(255,255,255,.15)' }]} ink={{ color: '#fff', fontSize: vfs(12) }} words={shortWords} onJump={jump} /> : null}{body}{inMeta}</LinearGradient>
          : <View style={[s.bub, s.them, bubbleLook(design(), false, isDark('chat')), mood && MOOD_BUBBLES[mood] ? { backgroundColor: MOOD_BUBBLES[mood][0] + '2E' } : skyGl ? { backgroundColor: skyGl.fillStrong, borderWidth: 1, borderColor: skyGl.line } : null, sky2 && !mood ? { backgroundColor: glassOf(CC.surface, sky2.glass) } : null]}>{quoted ? <MoodQuote q={quoted} cid={msg.convId} box={[s.quote, skyC && { borderLeftColor: skyC.accent, backgroundColor: skyC.surface2 }, loopWorn() && { borderLeftColor: SUN, backgroundColor: 'transparent' }]} ink={{ fontSize: vfs(12), color: skyC?.inkSoft ?? CC.inkSoft }} words={shortWords} onJump={jump} /> : null}{body}{inMeta}</View>}</SendFx>
        {Object.keys(reacts).length ? <Pressable disabled={!whoOn} onPress={() => setWho(w => !w)} style={[{ position: 'absolute', bottom: -14, zIndex: 2 }, v2 || !me ? { left: 8 } : { right: 8 }]} accessibilityRole="button" accessibilityLabel={$t('app.chat.screens.Chats.who_reacted', 'Who reacted')}><Fx on={moReact} kind="pop" changesOnly trigger={msg.reactions.length} style={[s.reacts, { position: 'relative', bottom: 0 }, skyGl && { backgroundColor: skyC!.bg, borderColor: skyGl.line }]}>{Object.entries(reacts).map(([k, n]) => <View key={k} style={{ flexDirection: 'row', alignItems: 'center' }} {...hover('react', moodR)}>{k.startsWith(':') ? <View><MoodEmoji tok={k} size={20} /><MoodBurst tok={k} count={n} /></View> : <BubbleMoji id={Number(k)} size={20} />}{n > 1 ? <Text style={{ fontSize: vfs(10), fontWeight: '700', color: CC.ink }}>{n}</Text> : null}</View>)}</Fx></Pressable> : null}{whoOn && who && msg.reactions.length ? <View style={{ alignSelf: me ? 'flex-end' : 'flex-start', marginTop: S.xl, backgroundColor: skyC?.bg ?? CC.surface, borderRadius: R.md, borderWidth: 1, borderColor: skyGl?.line ?? CC.line, paddingVertical: S.xs, paddingHorizontal: S.md, gap: S.xs }}>{msg.reactions.map((r: any, i: number) => <View key={i} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><BubbleMoji id={r.moji} size={18} /><Text style={{ flexShrink: 1, fontSize: vfs(13), color: skyC?.ink ?? CC.ink }}>{r.by === 'me' ? $t('app.chat.screens.Chats.you', 'You') : nameOf?.(r.by) ?? '…'}</Text></View>)}</View> : null}
      </Pressable>
      </Fx>
      </Mo></Vanishing>
      {waitReq ? <Text style={[ct.small, { fontSize: vfs(11), marginTop: 2 }, sky2?.word]} accessibilityRole="text">{$t('app.chat.screens.Chats.waiting_accept', 'Waiting for them to accept. Sends after.')}</Text> : null}
      <View style={{ flexDirection: 'row', gap: S.xs, marginTop: Object.keys(reacts).length ? 18 : 2, alignItems: 'center' }}>{/* room for the reaction that hangs under the bubble */}
        {msg.automatic ? <Text style={[ct.small, { fontSize: vfs(10), fontStyle: 'italic' }, sky2?.word]}>{$t('app.chat.BizChatTools.automatic', 'Automatic reply')} ·</Text> : null}
        {(msg.ref as any)?.type === 'teamReply' ? <Text style={[ct.small, { fontSize: vfs(10), fontStyle: 'italic' }, sky2?.word]}>{$t('app.chat.BizInbox.team_reply', 'Answered by the business’s team')} ·</Text> : null}
        {forwardedWords(msg) ? <Text style={[ct.small, { fontSize: vfs(10), fontStyle: 'italic' }, sky2?.word]}>{forwardedWords(msg)} ·</Text> : null}
        {v2 ? null : starPin}{(msg as any).kept ? <Text style={{ fontSize: vfs(10), fontWeight: '700', color: CC.teal }}>{$t("app.chat.screens.Chats.kept", "Kept")}</Text> : null}{msg.expiresAt ? <ChatIcon name="fade" size={11} color={CC.aqua} /> : null}
        {msg.unverified ? <Text style={[ct.small, { fontSize: vfs(10), color: CC.coral }, sky2?.word]}>{unverifiedSenderNote(name || 'this person')}</Text> : null}
        {msg.keyState ? <Text style={[ct.small, { fontSize: vfs(10), color: msg.keyState === 'changed' ? CC.coral : CC.inkSoft }, sky2?.word]}>{keyStateNote(name || 'this person', msg.keyState)}</Text> : null}
        {v2 ? null : (() => { const t = <Text style={[ct.small, { fontSize: vfs(10) }, skyC && { color: skyC.inkSoft }, sky2?.word]}>{msg.pending ? (msg.failed && !waitReq ? (msg.kind === 'file' ? msg.failed : $t('app.chat.screens.Chats.not_sent_retry', 'Not sent · Tap to try again')) : $t('app.chat.screens.Chats.sending', 'Sending…')) : msg.sendAt && msg.sendAt > Date.now() ? `Scheduled ${when(msg.sendAt)}` : when(msg.at)}</Text>; const b = msg.pending && msg.failed && !waitReq ? <Pressable onPress={() => retrySend(msg.id)} accessibilityRole="button" accessibilityLabel={$t('app.chat.screens.Chats.not_sent_retry', 'Not sent · Tap to try again')}>{t}</Pressable> : ownControls ? <Pressable onPress={onLong} hitSlop={{ top: 2, bottom: 14, left: 14, right: 14 }} accessibilityRole="button" accessibilityLabel={`${$t("app.chat.screens.Chats.message_actions", "Message actions")}, ${when(msg.at)}`}>{t}</Pressable> : t; return msg.pending ? <Mo motionKey="hush.r72_hush_messages_pending_clock_tick">{b}</Mo> : b; })()}<Mo motionKey="hush.r72_hush_messages_edited_label_fade" trigger={msg.edited}>{msg.edited && !v2 ? <Text style={[ct.small, { fontSize: vfs(10) }, sky2?.word]}> · edited</Text> : null}</Mo>{msg.silent ? <Text style={[ct.small, { fontSize: vfs(10) }, sky2?.word]} accessibilityLabel={$t("app.chat.screens.Chats.sent_silently", "Sent silently")}> · silent</Text> : null}{me && msg.status && !v2 ? <Fx on={moRead} kind="pop" changesOnly trigger={msg.status}><StatusMark status={msg.status} style={marks} onBubble={false} face={peer} dim={CC.inkSoft} read={'#2B8CFF'} /></Fx> : null}
      </View>
    </View>
  );
}
const viewsText = (left?: number | null) => left ? nOf(left, $t('app.chat.screens.Chats.n_views_1', '{n} view left'), $t('app.chat.screens.Chats.n_views', '{n} views left')) : $t('app.chat.screens.Chats.gone_after', 'gone after this view');
const fadeLabel = (v: number | null) => v == null ? $t('app.chat.screens.Chats.fade_off', 'Off') : v % 86400 === 0 ? nOf(v / 86400, $t('app.chat.screens.Chats.n_days_1', '{n} day'), $t('app.chat.screens.Chats.n_days', '{n} days')) : v % 3600 === 0 ? nOf(v / 3600, $t('app.chat.screens.Chats.n_hours_1', '{n} hour'), $t('app.chat.screens.Chats.n_hours', '{n} hours')) : $t('app.chat.screens.Chats.n_min', '{n} min').replace('{n}', num(Math.round(v / 60)));
/** features.clearChat (OFF): every message so far leaves this person's copy only; the plain line says copies already received stay. */
function ClearChatRow({ convId, show }: { convId: string; show: (m: string, e?: boolean) => void }) {
  if (!useSwitch('clearChat')) return null;
  return <CRow icon="trash" title={$t("app.chat.screens.Chats.clear_chat", "Clear chat")} sub={$t("app.chat.screens.Chats.clear_chat_sub", "Only your copy. Deleting can’t remove copies already received.")} onPress={async () => {
    if (!(await confirm({ title: $t("app.chat.screens.Chats.clear_chat_ask", "Clear every message in your copy?"), ok: $t("app.chat.screens.Chats.clear", "Clear"), destructive: true }))) return;
    call('POST', `/conv/${convId}/clear`).then(() => { chat.openConv(convId); show($t("app.chat.screens.Chats.cleared", "Cleared for you")); }).catch(e => show(e?.message ?? $t('app.chat.screens.Chats.not_cleared', 'Not cleared'), true)); }} />;
}

function ConvSettings({ c, onDone, show }: { c: Conv; onDone: () => void; show: (m: string, e?: boolean) => void }) {
  const moodOn = useConfig(x => (x.cfg.features as any).moodBubble === true);   // L1268 Mood Bubble (OFF)
  const mine = c.moodBubbles?.me;
  const setMood = (mood: string | null) => call('PUT', `/conv/${c.id}/mood-bubble`, { mood }).then(() => { chat.refreshConvs(); show(mood ? $t("app.chat.screens.Chats.mood_set", "Your bubbles here show this mood for a day") : $t("app.chat.screens.Chats.mood_cleared", "Mood cleared")); }).catch((e: any) => show(e?.message ?? $t('app.chat.screens.Chats.not_saved', 'Not saved'), true));
  const lockOn = useFeature('chatLock'); const pageOn = useConfig(x => (x.cfg.features as any).hushPerson === true);
  const safetyOn = useChatSafety();   // P11
  const modules = useChatModules();   // R155
  const ownOn = useSwitch('ownApps'), listOn = useSwitch('ownTogether'); const groupOn = useSwitch('shopGroupCart'), togetherOn = ((ownOn && listOn) || groupOn) && !c.request; const photoCol = useSwitch('photoColours'), photoNow = readBubble(c.theme);
  const convs = useChat(x => x.convs); const shown = useShown(); const sortPrefs = useChatPrefs(); const noSort = !!sortPrefs.noSort?.includes(c.id);
  const sorts = smartOn(useConfig(x => x.cfg.features) as any, sortPrefs.smartFolders); const fell = sorts && !c.folder ? autoFolders(convs.filter(x => shown(x.id)), sortPrefs.noSort)[c.id] : undefined;
  const safetyNumOn = useFeature('safetyNumbers'); const skyOnly = !!useSkyline('hush'); const skyMenu = [skyOnly, useFeature('lookCompact'), isSimple()].some(Boolean); const skyCalls = useFlag('calls'); const skyGroupCalls = useFlag('groupCalls'); const skyVideo = skyCalls && skyGroupCalls;
  const patch = (b: any, ok?: string) => chat.patchConv(c.id, b).then(() => ok && show(ok)).catch(e => show(e.message, true));
  const nav = useNavigation<any>(); const addons = useConfig(x => (x.cfg as any).addons?.hush); const fadeOn = useFlag('fadeChat'), noOffLines = useFeature('hideOffButtons');   // admin control (R44 #4)
  const fadeOffered = c.privacy ? c.privacy.offered : fadeOn; const fadeOptions = c.privacy?.options?.length ? c.privacy.options : [3600, 86400, 604800];   // server decides (4e811732); older server: the flag
  // R21: your own copy of this chat as a PDF (only when the admin switched chatExport on; sealed messages stay sealed)
  const exportOn = useConfig(x => x.cfg.features.chatExport === true) && !c.request && !keptPrivate(c); const [exporting, setExporting] = React.useState(false); const [exported, setExported] = React.useState(0); const moExport = useMotion('both.excel_pdf_export_done');   // R124 (OFF)
  const exportPdf = () => { if (exporting) return; setExporting(true); downloadPdf(`/conv/${encodeURIComponent(c.id)}/export.pdf`, `hush-chat-${asFileName(c.title)}`).then(m => { show(m); setExported(x => x + 1); }).catch(e => show(e.message, true)).finally(() => setExporting(false)); };
  return (
    <CCard style={{ marginBottom: S.md }}>
      <SectionsToolbar hush screen="ChatInfo" />
      {skyOnly && c.group && skyVideo ? <CRow icon="video" title={$t("app.chat.screens.Chats.group_video_call", "Group video call")} onPress={() => { onDone(); nav.navigate('GroupCall', { convId: c.id, media: 'video', title: c.title }); }} /> : null}
      {skyMenu && c.group ? <CRow icon="friends" title={$t("app.chat.screens.Chats.group_info", "Group info")} onPress={() => { onDone(); nav.navigate('GroupInfo', { id: c.id }); }} /> : null}
      {skyMenu ? <CRow icon="search" title={$t("app.chat.screens.Chats.search_this_chat", "Search this chat")} onPress={() => { onDone(); nav.navigate('ChatSearch', { convId: c.id }); }} /> : null}
      {!c.group && !c.self && pageOn && c.members[0]?.id ? <CRow icon="user" title={$t("app.chat.screens.Chats.profile", "Profile")} onPress={() => { onDone(); nav.navigate('HushPerson', { id: c.members[0].id }); }} /> : null}
      {c.group ? null : <TheirSnapScore uid={c.members[0]?.id} />}
      {c.group || c.self || c.request ? null : <><WhoBegins msgs={useChat.getState().msgs[c.id] ?? []} name={c.title} /><FriendsMay show={show} /></>}
      {c.group || c.request || !c.members[0]?.id ? null : <><BizCard uid={c.members[0].id} show={show} /><BizApiBar uid={c.members[0].id} show={show} /></>}
      <CollapsibleSection hush screen="ChatInfo" id="shared" index={0} title={$t("app.chat.screens.Chats.shared_in_this_chat", "Shared in this chat")}>
      <CRow icon="folder" title={$t("app.chat.screens.Chats.media_files_links", "Media, files & links")} sub={$t("app.chat.screens.Chats.everything_shared_in_this_chat", "Everything shared in this chat")} onPress={() => { onDone(); nav.navigate('ChatMedia', { id: c.id, title: c.title }); }} />
      <ChatLooks c={c} /><KiteDoor c={c} />
      {exportOn ? <Fx on={moExport && exported > 0} kind="stamp" trigger={exported} changesOnly><CRow icon="share" title={exporting ? 'Exporting…' : 'Export chat (PDF)'} sub={$t("app.chat.screens.Chats.your_own_copy_encrypted_messages_stay_en", "Your own copy; encrypted messages stay encrypted")} onPress={exportPdf} /></Fx> : null}
      <CRow icon="poll" title={$t("app.chat.screens.Chats.decisions", "Decisions")} sub={$t("app.chat.screens.Chats.what_this_chat_decided_in_polls", "What this chat decided in polls")} onPress={() => { onDone(); nav.navigate('ChatDecisions', { id: c.id, title: c.title }); }} />
      {addons?.pacts !== false ? <CRow icon="check" title={$t("app.chat.screens.Chats.pacts", "Pacts")} sub={$t("app.chat.screens.Chats.shared_checklists_for_this_chat", "Shared checklists for this chat")} onPress={() => nav.navigate('Pacts', { convId: c.id })} /> : null}
      {addons?.tab !== false ? <CRow icon="board" title={$t("app.chat.screens.Chats.hush_tab", "Hush Tab")} sub={$t("app.chat.screens.Chats.split_costs_who_owes_what", "Split costs · who owes what")} onPress={() => nav.navigate('HushTab', { convId: c.id })} /> : null}
      {togetherOn ? <CRow icon="user" title={$t('app.own.p.together', 'Order together')} sub={$t('app.own.p.together_sub', 'Everyone adds their own, one person orders')} onPress={() => nav.navigate('OwnTogether', { convId: c.id })} /> : null}
      {modules.map(m => <CRow key={m.route} icon="check" title={m.title} sub={m.sub} onPress={() => nav.navigate(m.route, { convId: c.id })} />)}
      {ADDON_ENTRIES.filter(e => e.needsConv && (addons as any)?.[e.flag?.split('.')[1] ?? ''] !== false).map(e => <CRow key={e.route} icon="spark" title={e.title} sub={e.sub} onPress={() => nav.navigate(e.route, { convId: c.id })} />)}
      </CollapsibleSection>
      <CollapsibleSection hush screen="ChatInfo" id="controls" index={1} title={$t("app.chat.screens.Chats.chat_controls", "Chat controls")}>
      <PrivateRow c={c} show={show} /><SecretRow c={c} show={show} />
      <CRow icon="pin" title={$t("app.chat.screens.Chats.pin_chat", "Pin chat")} right={<CToggle value={c.pinned} onChange={v => patch({ pinned: v })} label={$t("app.chat.screens.Chats.pin_chat", "Pin chat")} />} />
      <CRow icon="mute" title={$t("app.chat.screens.Chats.silent_vibe_mute", "Silent Vibe (mute)")} sub={c.mutedUntil ? `Until ${dateTime(c.mutedUntil, { weekday: 'short', hour: '2-digit', minute: '2-digit' })}` : undefined} right={<CToggle value={c.muted} onChange={v => patch({ muted: v })} label={$t("app.chat.screens.Chats.mute", "Mute")} />} />
      {!c.muted ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: 6 }}>{([[60, '1 hour'], [480, '8 hours'], [1440, '1 day'], [10080, '1 week']] as const).map(([m, l]) =>
        <CChip key={m} icon="mute" label={`Mute ${l}`} onPress={() => patch({ muteForMin: m })} />)}</View> : null}
      {lockOn || c.locked ? <CRow icon="lock" title={$t("app.chat.screens.Chats.vibe_lock", "Vibe Lock")} sub={$t("app.chat.screens.Chats.needs_device_authentication_to_open", "Needs device authentication to open")} right={<CToggle value={c.locked} onChange={v => patch({ locked: v })} label={$t("app.chat.screens.Chats.lock_chat", "Lock chat")} />} /> : null}
      <TranslateChat convId={c.id} locked={!!c.locked} />
      <DuetToggle c={c} />
      {!c.group && safetyNumOn ? <CRow icon="lock" title={$t('app.chat.screens.Chats.safety_number', 'Safety number')} sub={$t('app.chat.screens.Chats.safety_number_sub', 'Check that nobody reads along')} onPress={() => nav.navigate('SafetyNumber', { userId: (c.members as any)[0]?.id, name: c.title })} /> : null}
      <ChatExceptions convId={c.id} group={!!c.group} peerId={(c.members as any)[0]?.id} show={show} />
      <ClearChatRow convId={c.id} show={show} />
      {fadeOffered || c.fadeSec != null || !noOffLines ? <Text style={[ct.tiny, { marginTop: S.sm }]}>{$t("app.chat.screens.Chats.fade_chat_disappearing", "FADE CHAT (DISAPPEARING)")}</Text> : null}
      {!fadeOffered && (c.fadeSec != null || !noOffLines) ? <Text style={[ct.small, { marginVertical: S.sm }]}>{$t("app.chat.screens.Chats.disappearing_messages_are_turned_off_by_", "Disappearing messages are turned off by LoopVib.")}</Text> : null}
      {!fadeOffered && c.fadeSec != null ? <View style={{ flexDirection: 'row', marginBottom: S.sm }}><CChip label={$t("app.chat.screens.Chats.off", "Off")} icon="fade" active={false} onPress={() => patch({ fadeSec: null }, 'Fade timer off')} /></View> : null}{/* OFF is always allowed */}
      {fadeOffered ? <View style={{ flexDirection: 'row', gap: 6, flexWrap: 'wrap', marginVertical: S.sm }}>{([null, ...fadeOptions] as (number | null)[]).map(v => <CChip key={String(v)} label={fadeLabel(v)} icon="fade" active={c.fadeSec === v} onPress={() => patch({ fadeSec: v }, 'Fade timer updated')} />)}</View> : null}
      <VanishRow c={c} show={show} />
      {c.privacy?.inForce && c.privacy.words ? <Text style={[ct.small, { marginBottom: S.sm }]}>{c.privacy.words}</Text> : c.privacy && c.privacy.chosen && !c.privacy.inForce ? <Text style={[ct.small, { marginBottom: S.sm }]}>{$t("app.chat.screens.Chats.your_timer_is_kept_but_new_messages_don_", "Your timer is kept, but new messages don’t disappear while LoopVib has this turned off.")}</Text> : null}
      </CollapsibleSection>
      <CollapsibleSection hush screen="ChatInfo" id="organise" index={2} title={$t("app.chat.screens.Chats.folder_look", "Folder & look")}>
      <Text style={ct.tiny}>{$t("app.chat.screens.Chats.folder", "FOLDER")}</Text>
      <View style={{ flexDirection: 'row', gap: 6, flexWrap: 'wrap', marginVertical: S.sm }}>{[[null, 'None'], ['friends', 'Friends'], ['family', 'Family'], ['work', 'Work'], ...useChatLists.getState().lists.map(x => [x.id, x.name])].map(([v, l]) => <CChip key={String(v)} label={l as string} icon="folder" active={c.folder === v} onPress={() => { if (sorts) sortPrefs.setSort(c.id, v !== null); patch({ folder: v }); }} />)}</View>
      {fell ? <Text style={[ct.small, { marginBottom: S.sm }]}>{fell === 'family' ? $t("app.chat.screens.Chats.sorted_family", "Shown in Family automatically. Choose None to stop this.") : $t("app.chat.screens.Chats.sorted_work", "Shown in Work automatically. Choose None to stop this.")}</Text> : null}
      {sorts && noSort && !c.folder ? <View style={{ flexDirection: 'row', marginBottom: S.sm }}><CChip icon="folder" label={$t("app.chat.screens.Chats.sort_again", "Sort this chat automatically")} onPress={() => sortPrefs.setSort(c.id, true)} /></View> : null}
      <Text style={ct.tiny}>{$t("app.chat.screens.Chats.chat_canvas_bubble_theme", "CHAT CANVAS (BUBBLE THEME)")}</Text>
      <View style={{ flexDirection: 'row', gap: S.sm, marginVertical: S.sm }}>{Object.entries(BUBBLE_THEMES).map(([k, g]) => <Pressable accessibilityRole="button" key={k} onPress={() => patch({ theme: k })} accessibilityLabel={`Theme ${k}`}><LinearGradient colors={g} style={{ width: 40, height: 40, borderRadius: 12, borderWidth: (c.theme ?? 'aqua') === k ? 3 : 0, borderColor: CC.sun }} /></Pressable>)}{photoCol ? <Pressable accessibilityRole="button" onPress={() => { onDone(); nav.navigate('PhotoColours', { convId: c.id }); }} accessibilityLabel={$t('app.engines.Colours.title', 'Colours from a photo')} style={{ width: 40, height: 40, borderRadius: 12, borderWidth: photoNow ? 3 : 1, borderColor: photoNow ? CC.sun : CC.line, alignItems: 'center', justifyContent: 'center', overflow: 'hidden' }}>{photoNow ? <LinearGradient colors={photoNow} style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0 }} /> : null}<ChatIcon name="camera" size={18} color={photoNow ? '#fff' : CC.teal} /></Pressable> : null}</View>
      <WallpaperPicker c={c} patch={patch} show={show} />
      <SkyPick c={c} patch={patch} />
      <RoomMoodPicker cid={c.id} mood={c.roomMood} show={show} />
      {moodOn && !c.e2ee ? <>{/* L1268: a mood isn't sealed, so not in sealed chats (v1) */}
        <Text style={ct.tiny}>{$t("app.chat.screens.Chats.my_mood_here", "MY MOOD HERE (EVERYONE IN THIS CHAT SEES IT FOR A DAY)")}</Text>
        <View style={{ flexDirection: 'row', gap: 6, flexWrap: 'wrap', marginVertical: S.sm }}>
          {([['calm', $t("app.chat.screens.Chats.mood_calm", "Calm")], ['happy', $t("app.chat.screens.Chats.mood_happy", "Happy")], ['love', $t("app.chat.screens.Chats.mood_love", "Love")], ['focused', $t("app.chat.screens.Chats.mood_focused", "Focused")], ['celebrate', $t("app.chat.screens.Chats.mood_celebrate", "Celebrate")], ['low', $t("app.chat.screens.Chats.mood_low", "Low")]] as [string, string][]).map(([k, label]) =>
            <CChip key={k} label={label} active={mine === k} onPress={() => setMood(mine === k ? null : k)} />)}
          {mine ? <CChip label={$t("app.chat.screens.Chats.mood_none", "None")} onPress={() => setMood(null)} /> : null}
        </View>
      </> : null}
      </CollapsibleSection>
      <CollapsibleSection hush screen="ChatInfo" id="more" index={3} title={$t("app.chat.screens.Chats.more", "More")}>
      <Text style={[ct.tiny, { marginTop: S.sm }]}>{$t("app.chat.screens.Chats.more_2", "MORE")}</Text>
      <View style={{ flexDirection: 'row', gap: 6, flexWrap: 'wrap', marginVertical: S.sm }}>
        {keptPrivate(c) ? null : <CChip icon="share" label={$t("app.chat.screens.Chats.export_chat", "Export chat")} onPress={() => exportChat(c).then(ok => { if (ok) show($t("app.chat.screens.Chats.chat_saved", "Chat saved")); }).catch((e: any) => show(e?.message ?? $t('app.chat.screens.Chats.could_not_save_the_chat', 'Could not save the chat'), true))} />}
        <CChip icon="mic" label={$t("app.chat.screens.Chats.read_aloud", "Read aloud")} onPress={() => { const last = (useChat.getState().msgs[c.id] ?? []).filter(m => m.kind === 'text').slice(-1)[0]; if (last) Speech.speak(last.text); else show($t('app.chat.screens.Chats.nothing_to_read', 'Nothing to read'), true); }} />
        <CChip icon="folder" label={c.archived ? 'Unarchive' : 'Archive'} onPress={() => chat.archive(c.id, !c.archived).then(() => show(c.archived ? 'Moved back to Chats' : 'Archived')).catch(e => show(e.message, true))} />
        <CChip icon="bell" label={$t("app.chat.screens.Chats.mark_unread", "Mark unread")} onPress={() => { useChatPrefs.getState().toggleUnread(c.id, true); show($t('app.chat.screens.Chats.marked_unread', 'Marked unread')); }} />
      </View>
      </CollapsibleSection>
      {safetyOn && hasSafety(c) ? <CollapsibleSection hush screen="ChatInfo" id="safety" index={4} title={$t("app.chat.ChatSafety.title", "Safety")}><ChatSafety c={c} show={show} /></CollapsibleSection>
        : !c.group && !c.self && !c.request && c.members[0]?.id ? <CRow icon="shield" title={$t("app.chat.ChatSafety.report_or_block", "Report or block")} onPress={() => { onDone(); nav.navigate('SpeakUp', { target: { type: 'user', id: c.members[0].id } }); }} /> : null}{/* without the section there is still a way */}
      <CBtn small kind="ghost" title={$t("app.chat.screens.Chats.done", "Done")} onPress={onDone} />
    </CCard>
  );
}
export function LockGate({ onOpen, title }: { onOpen: () => void; title: string }) {
  const [msg, setMsg] = useState<string | null>(null); const moChatLock = useMotion('hush.chat_lock'); const [opened, setOpened] = useState(false);
  const unlock = async () => {
    if (Platform.OS === 'web' || !(await LocalAuthentication.hasHardwareAsync()) || !(await LocalAuthentication.isEnrolledAsync())) { setMsg('This device has no screen lock / biometrics set up, so the lock cannot be enforced here.'); onOpen(); return; }
    const r = await LocalAuthentication.authenticateAsync({ promptMessage: `Unlock ${title}` }); if (r.success) { if (moChatLock) { setOpened(true); setTimeout(onOpen, 380); } else onOpen(); } else setMsg('Not unlocked');
  };
  return (
    <CScreen><CHeader title={title} />
      <CCard style={{ alignItems: 'center', gap: S.md, paddingVertical: vsp(34) }}><Fx on={moChatLock && opened} kind="pop" trigger={opened}><ChatIcon name={opened ? 'key' : 'lock'} size={54} color={CC.teal} /></Fx><Text style={ct.h3}>{title === 'Hush' ? $t("app.chat.screens.Chats.hush_is_locked", "Hush is locked") : $t("app.chat.screens.Chats.this_chat_is_locked", "This chat is locked")}</Text><Text style={ct.small}>{$t("app.chat.screens.Chats.use_your_fingerprint_face_or_screen_lock", "Use your fingerprint, face or screen lock.")}</Text>
        <CBtn title={$t("app.chat.screens.Chats.unlock", "Unlock")} icon="key" onPress={unlock} />{msg ? <Text style={[ct.small, { textAlign: 'center' }]}>{msg}</Text> : null}</CCard>
    </CScreen>
  );
}

function NewChatScreen({ navigation, route }: any) {
  useEffect(() => { chat.ensure(); }, []);
  const addTo: string | undefined = route?.params?.addTo;  // HGV2-08: pick friends to add to an existing group
  const st = useChatParts('friends'); const [h, setH] = useState(''); const [found, setFound] = useState<any>(null); const [pick, setPick] = useState<string[]>([]); const [title, setTitle] = useState(''); const maxGroup = useLimit('maxGroupSize', 50);
  const { toast, show } = useCToast();
  const find = async () => { setFound(null); const v = h.trim().replace(/^@+/, ''); if (v.length < 2) { show($t('app.chat.screens.Chats.type_their_id_first', 'Type their @ID first'), true); return; } try { setFound(await chat.lookup(h.startsWith('@') ? h : '@' + h)); } catch (e: any) { show(e.message, true); } };
  const open = async (members: string[], t?: string) => { try { const c = await chat.newConv(members, t, route?.params?.module === 'glow' ? 'glow' : 'hush'); navigation.replace('ChatRoom', { id: c.id }); } catch (e: any) { show(e.message, true); } };
  // 26 Dec: friends are found by name and drawn 40 at a time (every friend was drawn at once, and the group's name and button came after the last one); who is picked, the name and the button stay on top
  const [who, setWho] = useState(''); const [most, setMost] = useState(40); const inGroup = useMemo(() => (addTo ? useChat.getState().convs.find(c => c.id === addTo)?.members.map(m => m.id) : undefined), [addTo]);
  const rows = useMemo(() => peopleRows({ me: null, q: who, friends: st.friends, following: [], found: [], hide: inGroup }).known, [who, st.friends, inGroup]);
  const simple = useSimple();   // simple version: one list of people to tap or tick (NewChatSimple)
  const isFriend = found && st.friends.some(f => f.id === found.id);
  const selfOn = useConfig(x => (x.cfg.features as any).selfChat === true);   // R164 "Message yourself" (OFF until the admin)
  const mine = async () => { try { const c = await call<{ id: string }>('POST', '/conv/self'); await chat.refreshConvs(); navigation.replace('ChatRoom', { id: c.id }); } catch (e: any) { show(e.message, true); } };
  if (simple) return <NewChatSimple navigation={navigation} glow={route?.params?.module === 'glow'} addTo={addTo} />;
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={$t("app.chat.screens.Chats.start_a_hush", "Start a Hush")} sub={$t("app.chat.screens.Chats.find_people_by_their_exact_id", "Find people by their exact @ID")} right={<View style={{ flexDirection: 'row' }}><CIconBtn name="camera" label={$t("app.chat.screens.Chats.scan_to_join", "Scan to join")} onPress={() => navigation.navigate('QrJoin')} /><CIconBtn name="qr" label={$t("app.chat.screens.Chats.my_code", "My code")} onPress={() => navigation.navigate('MyCode')} /></View>} />
      {selfOn && !addTo ? <CRow icon="star" title={$t("app.chat.screens.Chats.message_yourself", "Message yourself")} sub={$t("app.chat.screens.Chats.notes_links_and_files_only_you_see", "Notes, links and files only you see")} onPress={mine} /> : null}
      <FieldRow><View style={{ flex: 1 }}><CInput placeholder="@exact.id" value={h} onChangeText={t => setH(t.trim().toLowerCase())} autoCapitalize="none" /></View><CBtn title={$t("app.chat.screens.Chats.find", "Find")} icon="search" onPress={find} /></FieldRow>
      {found ? (
        <CCard style={{ marginBottom: S.lg }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}><CAvatar name={found.name} h={found.hue} size={54} /><View style={{ flex: 1 }}><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.xs }}><Text style={ct.h3}>{found.name}</Text>{found.verified ? <ChatIcon name="check" size={14} color={CC.teal} /> : null}</View><Text style={ct.small}>{found.handle}</Text>{found.bio ? <Text style={[ct.small, { marginTop: 2 }]}>{found.bio}</Text> : null}</View></View>
          <View style={{ flexDirection: 'row', gap: S.sm, marginTop: S.md }}>
            <CBtn small title={isFriend ? 'Message' : 'Send request message'} icon="chats" style={{ flex: 1 }} onPress={() => open([found.id])} />
            {!isFriend ? <CBtn small kind="ghost" title={$t("app.chat.screens.Chats.add_friend", "Add friend")} icon="friends" style={{ flex: 1 }} onPress={() => chat.friendRequest(found.handle).then(() => show($t('app.chat.screens.Chats.friend_request_sent', 'Friend request sent'))).catch(e => show(e.message, true))} /> : null}
          </View>
          {!isFriend ? <Text style={[ct.small, { marginTop: S.sm }]}>{$t("app.chat.screens.Chats.not_friends_yet_your_first_message_lands", "Not friends yet: your first message lands in their Request Gate.")}</Text> : null}
        </CCard>) : null}
      <Text style={[ct.tiny, { marginBottom: S.sm }]}>{addTo ? $t('app.chat.screens.NewChatSimple.add_people', 'Add people') : $t("app.chat.screens.Chats.new_group_pick_friends", "NEW GROUP · PICK FRIENDS")}</Text>
      {pick.length ? <CCard style={{ marginBottom: S.md }}>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.sm }}>{pick.map(id => <CChip key={id} icon="close" label={st.friends.find(f => f.id === id)?.name ?? id} onPress={() => setPick(pick.filter(x => x !== id))} />)}</View>
        {addTo ? <CBtn title={`Add ${pick.length} to the group`} icon="plus" onPress={() => call('POST', `/conv/${addTo}/members`, { ids: pick }).then(() => { chat.loadAll(); navigation.goBack(); }).catch((e: any) => show(e.message, true))} /> : pick.length >= 2 ? (<Ev motionKey="hush.r72_hush_chats_new_group_step_slide" kind="slide"><CInput label={$t("app.chat.screens.Chats.group_name", "Group name")} value={title} onChangeText={setTitle} placeholder={$t("app.chat.screens.Chats.weekend_plan", "Weekend plan")} /><CBtn title={`Create group (${pick.length + 1})`} icon="friends" onPress={() => open(pick, title || 'New group')} /><CBtn kind="ghost" style={{ marginTop: S.sm }} title={$t("app.chat.screens.Chats.party_chat_vanishes_in_24h", "Party Chat · vanishes in 24h")} icon="fade" onPress={async () => { try { const cv = await chat.newConv(pick, title || 'Party Chat'); await chat.patchConv(cv.id, { fadeSec: 86400 }); navigation.replace('ChatRoom', { id: cv.id }); } catch (e: any) { show(e.message, true); } }} /></Ev>) : <Text style={ct.small}>{$t("app.chat.screens.Chats.pick_2_friends_to_start_a_group", "Pick 2+ friends to start a group.")}</Text>}
      </CCard> : !addTo && st.friends.length ? <Text style={ct.small}>{$t("app.chat.screens.Chats.pick_2_friends_to_start_a_group", "Pick 2+ friends to start a group.")}</Text> : null}
      {st.friends.length ? <CInput value={who} onChangeText={t => { setWho(t); setMost(40); }} autoCapitalize="none" autoCorrect={false} maxLength={40} placeholder={$t('app.chat.screens.Chats.friend_by_name', 'Find a friend by name')} accessibilityLabel={$t('app.chat.screens.Chats.friend_by_name', 'Find a friend by name')} /> : null}
      {rows.slice(0, most).map(f => <Ev key={f.id} motionKey="hush.r72_hush_chats_contact_pick_chip" kind="pop" when={pick.includes(f.id)} trigger={pick.includes(f.id)}><CRow title={f.name} sub={f.handle} right={<CToggle value={pick.includes(f.id)} onChange={v => { if (v && pick.length + 1 >= maxGroup) return show(`Groups can have up to ${maxGroup} people`, true); setPick(v ? [...pick, f.id] : pick.filter(x => x !== f.id)); }} label={`Add ${f.name}`} />} /></Ev>)}
      {rows.length > most ? <CBtn kind="ghost" title={$t('app.next.more', 'Show more')} onPress={() => setMost(most + 40)} /> : null}
      {st.friends.length && !rows.length ? <Text style={ct.small}>{who.trim() ? $t('app.chat.screens.Chats.no_friend_named', 'No friend with that name.') : $t('app.chat.screens.Chats.all_in_group', 'Your friends are all in this group already.')}</Text> : null}
      {!st.friends.length ? <PartEnd part="friends" none={<Text style={ct.small}>{$t('app.chat.screens.People.no_friends_yet', 'No friends yet. Find someone with the box above.')}</Text>} /> : null}
    </CScreen>{toast}</View>
  );
}
export const NewChat = withVault('NewChat', NewChatScreen);

import { GlowShareTop } from '../GlowShareTop';
export function ShareToChat({ navigation, route }: any) {
  const shown = useShown();
  const { type, id, title, party } = route?.params ?? {}; const place = type === 'place' ? route.params as { lat: number; lng: number } : null; /* a public place picked on the map (travelSendPlace): sent as the same place card as Place Drop */ const st = useChatParts('convs', 'ready'); const [note, setNote] = useState(''); const { toast, show } = useCToast(); const [sentTo, setSentTo] = useState<string | null>(null);
  const dragOn = useFeature('dragShare'); const [dropping, setDropping] = useState(false);   // CALLS_15DEC #25 (OFF)
  useEffect(() => { if (!st.ready) chat.loadAll().catch(() => {}); }, []);
  if (!online()) return <SignInNeeded navigation={navigation} />;
  const glow = route?.params?.from === 'glow', to = st.convs.filter(c => shown(c.id) && !c.request && (!glow || c.module === 'glow'));
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={place ? $t('app.chat.screens.Chats.send_place', 'Send a place') : type === 'learn' || type === 'film' || type === 'words' ? $t('app.chat.screens.Chats.send_learn', 'Send in Hush') : party ? 'Watch-party' : type === 'loop' ? 'Draft Bridge' : route?.params?.from === 'glow' ? $t('app.chat.screens.Chats.share', 'Share') : 'Post2Chat'} sub={place ? $t('app.chat.screens.Chats.send_place_sub', 'Pick a chat. It gets this place, never where you are.') : party ? 'Pick a chat — everyone there watches in sync' : type === 'loop' ? $t('app.chat.screens.Chats.send_an_unpublished_draft_to_a', 'Send an unpublished draft to a friend for feedback') : $t('app.chat.screens.Chats.share_privately_into_a_chat', 'Share privately into a chat')} />
      <CCard style={{ marginBottom: S.md }}><Text style={ct.tiny}>{place ? 'PLACE' : type === 'words' ? 'MESSAGE' : type === 'film' ? 'FILM' : type === 'loop' ? 'PRIVATE DRAFT' : type === 'mood' ? 'MOOD' : type === 'profile' ? 'PROFILE' : type === 'learn' ? 'LEARN ROUTE' : 'POST'}</Text><Text style={[ct.h3, { marginTop: S.xs }]}>{title?.trim() || (type === 'post' ? $t("app.chat.screens.Chats.photo_or_video", "A photo or video") : id)}</Text></CCard>
      <CInput label={$t("app.chat.screens.Chats.add_a_note_optional", "Add a note (optional)")} value={note} onChangeText={setNote} placeholder={type === 'loop' ? $t('app.chat.screens.Chats.be_honest_does_the_hook_land', 'Be honest — does the hook land?') : $t('app.chat.screens.Chats.thought_of_you', 'Thought of you')} />
      {route?.params?.from === 'glow' ? <GlowShareTop shown={shown} id={id} text={title} type={type} note={note} onSent={(t, hush) => { show(hush ? $t('app.chat.screens.Chats.sent_hush', 'Sent. It is in your Hush chat with {name}').replace('{name}', t) : `Sent to ${t}`); setTimeout(() => navigation.goBack(), hush ? 1400 : 700); }} onError={m => show(m, true)} /> : null}
      {party ? <PartyCodeRow navigation={navigation} /> : null}
      {dragOn && !party && !place && type !== 'film' && type !== 'words' ? <DragShare busy={!!sentTo || dropping} title={title?.trim() || $t("app.chat.screens.Chats.photo_or_video", "A photo or video")} convs={st.convs.filter(c => shown(c.id) && !c.request)} onDrop={c => { setDropping(true); chat.share(c.id, type, id, note).then(() => { setSentTo(c.id); show(`Sent to ${c.title}`); setTimeout(() => navigation.goBack(), 700); }).catch(e => show(e.message, true)).finally(() => setDropping(false)); }} /> : null}
      {!to.length ? <PartEnd part="convs" none={glow ? null : <Text style={ct.small}>{$t('app.chat.screens.Chats.no_chats_here_yet', 'No chats here yet')}</Text>} /> : null}
      {to.map(c => <CRow key={c.id} icon={c.group ? 'friends' : 'chats'} title={c.title} sub={c.group ? 'Group' : c.members[0]?.handle} right={sentTo === c.id ? <Mo motionKey="hush.r72_hush_media_private_share_targets_tick" now><ChatIcon name="check" size={18} color={CC.teal} /></Mo> : undefined} onPress={() => party ? chat.share(c.id, type, id, note || 'Join my watch-party').then(() => navigation.replace('WatchParty', { convId: c.id, postId: id })).catch(e => show(e.message, true)) : (place ? chat.send(c.id, { text: tok.place(place.lat, place.lng, String(title ?? '')) }).then(() => (note.trim() ? chat.send(c.id, { text: note.trim() }) : null)) : type === 'words' ? chat.send(c.id, { text: [note.trim(), String(title ?? '').trim()].filter(Boolean).join('\n\n') }) : type === 'film' ? import('../filmTo').then(x => x.filmTo(c.id, route.params.film, note)) : chat.share(c.id, type, id, note)).then(() => { setSentTo(c.id); show(`Sent to ${c.title}`); setTimeout(() => navigation.goBack(), 700); }).catch(e => show(e.message, true))} />)}
    </CScreen>{toast}</View>
  );
}

function ChatSearchScreen({ navigation, route }: any) {
  const shown = useShown();
  // curated #026: with route.params.convId it searches one chat — server results plus, for end-to-end encrypted
  // messages the server can't read, a search of the decrypted messages already on this device.
  const convId: string | undefined = route?.params?.convId;
  const lockOn = useFeature('chatLock');   // a locked chat is searched from inside it
  const jumpOn = useConfig(c => (c.cfg.features as any).searchJump === true);   // features.searchJump (OFF): open the chat at the found message
  const [q, setQ] = useState(''); const [res, setRes] = useState<Msg[] | null>(null); const [err, setErr] = useState<string | null>(null); const st = useChatParts('convs');
  const conv = convId ? st.convs.find(x => x.id === convId) : undefined;
  // curated #022 filters: who sent it, when, what kind. A filter alone (no text) is a valid search.
  const [who, setWho] = useState<'' | 'me' | 'them'>(''); const [span, setSpan] = useState<0 | 7 | 30 | 365>(0); const [kind, setKind] = useState<'' | 'media' | 'file' | 'voice' | 'link'>('');
  const filtered = !!(who || span || kind);
  useEffect(() => {
    if (q.trim().length < 2 && !filtered) { setRes(null); return; }
    const t = setTimeout(() => {
      const needle = q.trim().toLowerCase();
      const since = span ? Date.now() - span * 86400_000 : undefined;
      const peer = conv && !conv.group ? conv.members[0]?.id : undefined;
      const sender = who === 'me' ? 'me' : who === 'them' ? peer : undefined;
      const local = convId && !kind ? (useChat.getState().msgs[convId] ?? []).filter(m => !m.deleted && m.kind !== 'viewonce' && m.kind !== 'snap' && (!needle || (m.plain ?? m.text ?? '').toLowerCase().includes(needle))
        && (!since || m.at >= since) && (!who || (who === 'me') === (m.from === 'me'))) : [];
      chat.search(q.trim(), convId, { sender, since, type: kind || undefined }).then(r => { setErr(null); const seen = new Set(r.map(m => m.id)); setRes([...r, ...local.filter(m => !seen.has(m.id))].sort((a, b) => b.at - a.at)); })
        .catch(e => { setRes(local); setErr(local.length ? null : (e?.message ?? $t('app.chat.screens.Chats.search_failed', 'Search failed'))); });
    }, 300);
    return () => clearTimeout(t);
  }, [q, convId, who, span, kind]);
  const free = (cid: string) => cid === convId || !behindLock(st.convs, lockOn, cid);
  return (
    <CScreen>
      <CHeader title={conv ? `Search in ${conv.title}` : 'Find Anything'} sub={conv ? $t('app.chat.screens.Chats.only_this_chat', 'Only this chat') : $t('app.chat.screens.Chats.search_your_messages', 'Search your messages')} />
      <CInput placeholder={conv ? $t('app.chat.screens.Chats.search_this_chat', 'Search this chat') : $t('app.chat.screens.Chats.search_messages', 'Search messages')} value={q} onChangeText={setQ} autoFocus accessibilityLabel={conv ? $t('app.chat.screens.Chats.search_this_chat', 'Search this chat') : $t('app.chat.screens.Chats.search_messages', 'Search messages')} />
      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginBottom: S.sm }} contentContainerStyle={{ gap: 6 }}>
        {(conv && !conv.group ? [['', 'Anyone'], ['me', 'Me'], ['them', conv.title]] : [['', 'Anyone'], ['me', 'Me']]).map(([k, l]) => <CChip key={'w' + k} label={l} active={who === k} onPress={() => setWho(k as any)} />)}
        {([[0, 'Any time'], [7, '7 days'], [30, '30 days'], [365, 'This year']] as const).map(([k, l]) => <CChip key={'s' + k} label={l} active={span === k} onPress={() => setSpan(k)} />)}
        {([['', 'All'], ['media', 'Photos & videos'], ['file', 'Files'], ['voice', 'Voice'], ['link', 'Links']] as const).map(([k, l]) => <CChip key={'k' + k} label={l} active={kind === k} onPress={() => setKind(k)} />)}
      </ScrollView>
      {err ? <Text style={[ct.small, { color: CC.coral }]} accessibilityRole="alert">{err}</Text> : null}
      {res?.filter(m => shown(m.convId) && free(m.convId)).map(m => { const c = st.convs.find(x => x.id === m.convId); return <Ev key={m.id} motionKey="hush.search_chats" kind="rise"><Mo motionKey="hush.r72_hush_chats_search_result_highlight_fade"><CRow icon="chats" title={shortWords(m.plain ?? m.text)} sub={`${conv ? (m.from === 'me' ? 'You' : 'Them') : c?.title ?? $t('app.chat.screens.Chats.chat', 'Chat')} · ${when(m.at)}`} onPress={() => navigation.navigate('ChatRoom', jumpOn ? { id: m.convId, at: m.id, tap: Date.now() } : { id: m.convId })} /></Mo></Ev>; })}
      {/* a blank page would say there is a match in a hidden chat */ res && !res.some(m => shown(m.convId) && free(m.convId)) ? <Text style={ct.small}>{q.trim() ? `No messages match “${q.trim()}”.` : 'No messages match these filters.'}</Text> : null}
      {kind && kind !== 'link' ? <Text style={[ct.small, { marginTop: 6 }]}>{$t("app.chat.screens.Chats.end_to_end_encrypted_messages_are_search", "End-to-end encrypted messages are searched only by text, on this phone.")}</Text> : null}
    </CScreen>
  );
}
/** Proposal P07: every poll in this chat with its current leader, newest first; tap to jump back to the chat. */
export function ChatDecisions({ navigation, route }: any) {
  const id: string = route?.params?.id; const msgs = useChat(useShallow(x => x.msgs[id] ?? []));
  useEffect(() => { chat.openConv(id).catch(() => {}); }, [id]);
  const polls = msgs.filter(m => m.kind === 'poll' && m.poll && !m.deleted).slice().reverse();
  return (
    <CScreen><CHeader title={$t("app.chat.screens.Chats.decisions", "Decisions")} sub={route?.params?.title} />
      {polls.length ? polls.map(m => { const opts = m.poll!.options; const total = opts.reduce((a, o) => a + o.votes, 0); const top = Math.max(...opts.map(o => o.votes));
        const leaders = opts.filter(o => o.votes === top && top > 0).map(o => o.text);
        return <CRow key={m.id} icon="poll" title={m.poll!.q} sub={`${leaders.length === 1 ? $t('app.chat.screens.Chats.leading', 'Leading: {x}').replace('{x}', () => leaders[0]) : leaders.length ? $t('app.chat.screens.Chats.tied', 'Tied: {x}').replace('{x}', () => leaders.join(' / ')) : $t('app.chat.screens.Chats.no_votes', 'No votes yet')} · ${nOf(total, $t('app.chat.screens.Chats.n_votes_1', '{n} vote'), $t('app.chat.screens.Chats.n_votes', '{n} votes'))} · ${when(m.at)}`}
          onPress={() => navigation.navigate('ChatRoom', { id, at: m.id, tap: Date.now() })} />; })
        : <Text style={ct.small}>{$t("app.chat.screens.Chats.no_polls_in_this_chat_yet_use_decision_t", "No polls in this chat yet. Use Decision Tap or the poll option when you write a message.")}</Text>}
    </CScreen>
  );
}
export function Starred({ navigation, topSlot }: any) {
  const inView = useShown();   // vault: starred messages of hidden chats never show here
  const st = useChatParts('convs'); const [all, setAll] = useState<Msg[]>([]); const [label, setLabel] = useState<string | null>(null);
  const [editing, setEditing] = useState<string | null>(null); const [draft, setDraft] = useState(''); const { toast, show } = useCToast();
  const lockOn = useFeature('chatLock'); const [again, setAgain] = useState(0);
  const unstarOn = useConfig(x => (x.cfg.features as any).starUnstar === true); const { going, leave } = useLeave('hush.r72_hush_chats_unstar_fade');   // R72 (OFF)
  const unstar = (m: Msg) => { if (going.has(m.id)) return; leave(m.id, () => chat.msgAction(m.convId, m.id, 'star').then(() => setAll(xs => xs.filter(x => x.id !== m.id))).catch(e => show(e.message, true))); };
  // one call (GET /me/starred, vibeloop6): 50 at a time, newest first; "Load more" asks for the next page
  const [next, setNext] = useState<string | null>(null); const [moreBusy, setMoreBusy] = useState(false);
  useEffect(() => { let live = true; chat.starredBox().then(r => { if (live) { setAll(r.rows); setNext(r.next); setMissed(0); } }).catch(() => { if (live) setMissed(1); }); return () => { live = false; }; }, [lockOn, again]);
  const loadRest = () => { if (!next || moreBusy) return; setMoreBusy(true); chat.starredBox(next).then(r => { setAll(xs => [...xs, ...r.rows.filter(m => !xs.some(x => x.id === m.id))]); setNext(r.next); }).catch(() => setMissed(1)).finally(() => setMoreBusy(false)); };
  const [missed, setMissed] = useState(0);
  const visible = starBox(all, st.convs, inView, lockOn, Date.now());   // counts and labels too: a hidden chat's label says something
  const labels = [...new Set(visible.map(m => m.starLabel).filter(Boolean) as string[])].sort();
  const shown = label ? visible.filter(m => m.starLabel === label) : visible;
  const save = (m: Msg) => call<Msg>('PUT', `/messages/${m.id}/star-label`, { label: draft.trim() || null })  // curated #025: private label
    .then(r => { setAll(xs => xs.map(x => (x.id === m.id ? { ...x, starLabel: r.starLabel } : x))); setEditing(null); }).catch(e => show(e.message, true));
  return (
    <CScreen><CHeader title={isSimple() ? $t("app.chat.screens.MeSimple.starred", "Starred messages") : $t("app.chat.screens.Chats.star_box", "Star Box")} sub={`${visible.length} saved messages`} />
      {topSlot}{toast}
      {labels.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: S.sm }}>
        <CChip label={$t("app.chat.screens.Chats.all", "All")} active={!label} onPress={() => setLabel(null)} />{labels.map(l => <CChip key={l} label={l} active={label === l} onPress={() => setLabel(l)} />)}</View> : null}
      {shown.map(m => <Leaving key={m.id} going={going.has(m.id)}>
        <CRow icon="star" title={shortWords(m.plain ?? m.text) || (m.poll ? `${$t('app.chat.screens.Chats.poll_word', 'Poll')}: ${m.poll.q}` : m.attachment?.name ?? $t('app.chat.screens.Chats.a_message', 'A message'))} sub={`${m.starLabel ? `${m.starLabel} · ` : ''}${st.convs.find(c => c.id === m.convId)?.title ?? ''} · ${when(m.at)}`} onPress={() => navigation.navigate('ChatRoom', { id: m.convId })}
          right={<Text onPress={() => { setEditing(m.id); setDraft(m.starLabel ?? ''); }} accessibilityRole="button" accessibilityLabel={$t("app.chat.screens.Chats.label_this_message", "Label this message")} style={{ color: CC.teal, fontWeight: '700', padding: vsp(6) }}>{$t("app.chat.screens.Chats.label", "Label")}</Text>} />
        {unstarOn ? <View style={{ flexDirection: 'row', marginTop: -4, marginBottom: 6 }}><CChip label={$t("app.chat.screens.Chats.unstar", "Unstar")} onPress={() => unstar(m)} /></View> : null}
        {editing === m.id ? <FieldRow style={{ gap: 6, marginBottom: 6 }}>
          <View style={{ flex: 1 }}><CInput placeholder={$t("app.chat.screens.Chats.e_g_recipes_work_travel", "e.g. Recipes, Work, Travel")} value={draft} onChangeText={setDraft} maxLength={24} autoFocus /></View>
          <CChip label={$t("app.chat.screens.Chats.save", "Save")} onPress={() => save(m)} /><CChip label={$t("app.chat.screens.Chats.cancel", "Cancel")} onPress={() => setEditing(null)} /></FieldRow> : null}
      </Leaving>)}
      {missed ? <><Text style={ct.small} accessibilityRole="alert">{$t("app.chat.screens.Chats.some_not_loaded", "Some chats couldn’t be loaded, so starred messages may be missing.")}</Text><CBtn small kind="ghost" title={$t("app.chat.screens.Chats.try_again", "Try again")} onPress={() => setAgain(n => n + 1)} /></> : null}
      {!visible.length && !missed ? <Text style={ct.small}>{$t("app.chat.screens.Chats.long_press_a_message_and_choose_star", "Long-press a message and choose Star.")}</Text> : null}
      {next ? <CBtn kind="ghost" small icon="star" title={moreBusy ? $t('app.chat.screens.Chats.star_more_busy', 'Looking…') : $t('app.chat.screens.Chats.star_more', 'Load more')} onPress={loadRest} style={{ alignSelf: 'center', marginTop: S.sm }} /> : null}
    </CScreen>
  );
}
const make_s = () => StyleSheet.create(roomShapes({
  fab: { position: 'absolute', right: 18, bottom: 110 }, fabIn: { width: 58, height: 58, borderRadius: 20, alignItems: 'center', justifyContent: 'center' },
  unread: { minWidth: 22, minHeight: 22, borderRadius: 8, backgroundColor: CC.teal, alignItems: 'center', justifyContent: 'center', paddingHorizontal: vsp(5) },
  bub: { paddingHorizontal: vsp(14), paddingVertical: vsp(10), borderRadius: 20 }, them: { backgroundColor: CC.surface, borderBottomLeftRadius: 6, borderWidth: 1, borderColor: CC.line },
  quote: { borderLeftWidth: 3, borderLeftColor: CC.teal, backgroundColor: CC.tealSoft, borderRadius: 8, paddingHorizontal: S.sm, paddingVertical: S.xs, marginBottom: 6 },
  reacts: { position: 'absolute', bottom: -14, flexDirection: 'row', gap: 2, backgroundColor: CC.surface, borderRadius: 12, paddingHorizontal: S.xs, paddingVertical: vsp(1), borderWidth: 1, borderColor: CC.line },
  pollOpt: { minHeight: 44, paddingVertical: S.xs, borderRadius: 12, backgroundColor: CC.surface, marginTop: 6, flexDirection: 'row', alignItems: 'center', paddingHorizontal: vsp(10), overflow: 'hidden', borderWidth: 1, borderColor: CC.line },
  pollFill: { position: 'absolute', left: 0, top: 0, bottom: 0, backgroundColor: CC.tealSoft },
  sheet: { position: 'absolute', left: 10, right: 10, bottom: 100, backgroundColor: CC.surface, borderRadius: 24, padding: vsp(14), borderWidth: 1, borderColor: CC.line, zIndex: 60, shadowColor: '#000', shadowOpacity: 0.15, shadowRadius: 18, elevation: 10 },
  composerWrap: { paddingHorizontal: vsp(10), paddingTop: vsp(6), backgroundColor: CC.bg },
  composer: { flexDirection: 'row', alignItems: 'flex-end', gap: S.sm, backgroundColor: CC.surface, borderRadius: R.lg, padding: vsp(6), borderWidth: 1, borderColor: CC.line },
  round: { width: 40, height: 40, marginBottom: 2 /* one middle with the 44 px buttons beside it */, borderRadius: 14, backgroundColor: CC.bg, alignItems: 'center', justifyContent: 'center' },
  input: { flex: 1, minHeight: 44, maxHeight: 110, fontSize: vfs(15), fontWeight: '500', color: CC.ink, paddingTop: vsp(14), paddingBottom: vsp(14) /* the last line stands on the middle of the buttons; Android had its own room under it */ }, send: { width: 44, height: 44, borderRadius: 15, alignItems: 'center', justifyContent: 'center' },
  replyBar: { flexDirection: 'row', alignItems: 'center', gap: S.sm, backgroundColor: CC.surface, borderRadius: 14, padding: S.sm, marginBottom: 6, borderWidth: 1, borderColor: CC.line },
  attach: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 6, marginBottom: 6 },
  mine: { borderBottomRightRadius: 6 }, pollMine: {},
}, loopWorn()));

/** The end of the chat list. Owner, 15 Dec: no connection or encryption text here; how messages are protected is on Hush's About page (and Me).
 *  Only a lost connection is said, because messages are late then. */
function LiveFooter() {
  const now = useRealtime(s => s.status); const [st, setSt] = useState(now);
  useEffect(() => { if (now === 'live' || now === 'off') return setSt(now); const t = setTimeout(() => setSt(now), 2500); return () => clearTimeout(t); }, [now]);   // back from the photo picker: connected again before anyone reads this
  const skyBar = !!useSkyline('hush'); const ins = useSafeAreaInsets();
  return (
    <View style={{ alignItems: 'center', marginTop: S.lg, paddingBottom: vsp(72) + (skyBar ? 78 + Math.max(ins.bottom, 14) : 0) /* clear of the new chat button, and of Skyline's floating tab bar (check #8) */ }}>
      {st === 'live' || st === 'off' ? null : <Text style={[ct.small, { textAlign: 'center' }]}>{$t('app.chat.screens.Chats.reconnecting', 'Reconnecting…')}</Text>}
    </View>
  );
}
const make_st2 = () => StyleSheet.create({
  noteCell: { alignItems: 'center', width: 78 },
  bubble: { minHeight: 30, maxWidth: 78, backgroundColor: CC.surface, borderRadius: 14, paddingHorizontal: S.sm, paddingVertical: vsp(5), marginBottom: S.xs, borderWidth: 1, borderColor: CC.line, justifyContent: 'center',
    shadowColor: '#0C1E28', shadowOpacity: 0.06, shadowRadius: 6, shadowOffset: { width: 0, height: 2 }, elevation: 1 },
  bubbleT: { fontSize: vfs(11), fontWeight: '600', color: CC.ink, textAlign: 'center' },
});
export const ChatSearch = withVault('ChatSearch', ChatSearchScreen);

/** "Translate this chat" (owner, 4 Dec): one person's own choice; the others aren't told. Our own model, nothing kept. */
const LANG_NAMES: Record<string, string> = { en: 'English', as: 'Assamese', bn: 'Bengali', brx: 'Bodo', doi: 'Dogri', gu: 'Gujarati', hi: 'Hindi', kn: 'Kannada', ks: 'Kashmiri', kok: 'Konkani', mai: 'Maithili', ml: 'Malayalam', mni: 'Manipuri', mr: 'Marathi', ne: 'Nepali', or: 'Odia', pa: 'Punjabi', sa: 'Sanskrit', sat: 'Santali', sd: 'Sindhi', ta: 'Tamil', te: 'Telugu', ur: 'Urdu' };
const langName = (l: string) => $t(`app.lang.${l}`, LANG_NAMES[l] ?? l);
function TranslateChat({ convId, locked }: { convId: string; locked: boolean }) {
  const s = useStyles(make_s, 'chat.Chats.s');
  const on = useFeature('translation'); const lang = useShownLang(); const setTr8 = useChatTranslate(s => s.set);
  const [st, setSt] = useState<{ auto: boolean; target: string | null; available?: boolean } | null>(null); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { if (on && !locked) call<any>('GET', `/conv/${encodeURIComponent(convId)}/translate`).then(setSt).catch(e => setErr(e.message)); }, [on, locked, convId]);
  if (!on) return null;
  if (locked) return <Text style={[ct.small, { marginVertical: S.sm }]}>{$t('app.chat.screens.Chats.translate_never_locked', 'Translation is never used in a locked chat.')}</Text>;
  const put = (auto: boolean, target: string | null) => call<any>('PUT', `/conv/${encodeURIComponent(convId)}/translate`, { auto, target })
    .then(r => { setSt({ ...st, ...r }); setErr(null); setTr8({ convId, target: r.auto ? r.target : null, locked: false }); }).catch(e => setErr(e.message));
  const target = st?.target || (TR_LANGS.includes(lang) ? lang : 'en');
  return <View>
    <CRow icon="spark" title={$t('app.chat.screens.Chats.translate_this_chat', 'Translate this chat')} sub={st?.available === false ? $t('app.chat.screens.Chats.translate_not_set_up', 'Translation isn\'t set up yet') : st?.auto ? `${$t('app.chat.screens.Chats.translate_into', 'New messages into')} ${langName(target)} · ${$t('app.chat.screens.Chats.translate_counts', 'counts toward your daily translations · only you see this')}` : $t('app.chat.screens.Chats.translate_off', 'Off · only you see this')}
      right={<CToggle value={!!st?.auto} onChange={v => put(v, v ? target : null)} label={$t('app.chat.screens.Chats.translate_this_chat', 'Translate this chat')} />} />
    {st?.auto ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: 6 }}>{TR_LANGS.map(l => <CChip key={l} label={langName(l)} active={l === target} onPress={() => put(true, l)} />)}</View> : null}
    {err ? <Text style={ct.small}>{err}</Text> : null}</View>;
}
/** Party: the way in for somebody with a code or an invite (partyJoin / partyInvite, OFF). */
function PartyCodeRow({ navigation }: any) {
  const join = useFeature('partyJoin'), inv = useFeature('partyInvite');
  return join || inv ? <CRow icon="friends" title={$t('app.chat.screens.Chats.party_code', 'Join a party')} sub={$t('app.chat.screens.Chats.party_code_sub', 'With a code or an invite')} onPress={() => navigation.navigate('PartyJoin')} /> : null;
}

/** "Likely spam" on a message request (RAJI Shield, next phase, OFF): the reasons come from LoopVib's own counts; Block and report is the button below. */
function SpamLine({ peer }: { peer: string }) {
  const [v, setV] = useState<{ likelySpam: boolean; why: string[]; newAccount?: boolean } | null>(null);
  useEffect(() => { call<{ likelySpam: boolean; why: string[]; newAccount?: boolean }>('GET', `/rji/shield/sender/${peer}`).then(setV).catch(() => setV(null)); }, [peer]);
  if (!v?.likelySpam) return v?.newAccount ? <Text style={[ct.small, { marginTop: S.xs }]}>{$t('app.chat.screens.Chats.new_account', 'New account: first message from this person')}</Text> : null;
  return <Text accessibilityLiveRegion="polite" style={[ct.small, { color: CC.ink, fontWeight: '700', marginTop: S.xs }]}>{$t('app.chat.screens.Chats.likely_spam', 'Likely spam')}: {v.why.join(', ')}</Text>;
}
