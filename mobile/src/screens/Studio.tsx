import { vfs } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { guardWords } from '../engines/guard';
import { KeywordHelp } from '../components/KeywordHelp';   // vl10 keyword help (keywordSuggest, OFF)
import { ActingAsChip } from '../components/ActingAsChip';
import { PublishCheck, type CheckFacts } from '../components/PublishCheck'; import { publishWarnings } from '../lib/publishCheck';
import { TourSpot } from '../components/Tour';
import { MovingChoice } from '../components/StoryMore';
import { QuizPick } from './MoreParts'; import { quizBody } from '../lib/moreParts';
import { confirm } from '../lib/dialog';
import { nightHold } from '../handy/live/night';
import { CleanVideo } from '../components/CleanVideo';
import { useSound } from '../lib/soundPrefs';
import { hushShown } from '../lib/sides';
import { toBox, fromBox } from '../lib/mojiText';
import { liveSheet } from '../theme/liveSheet';
import { autoSaveOwn } from '../lib/gallery'; import { RecentShots } from '../components/RecentShots';
import { publishProblem } from '../lib/publishRules';
import { mediaUri } from '../lib/mediaUri';
import { handedOn } from '../lib/tray';
import { takeDropped } from '../components/WebExtras';
import { VoicePick, stopText } from '../components/VoiceFx';
import { voiceOf, voiceStop, waitsForVoice } from '../lib/voiceFx';
import { colourName } from '../lib/colourName';
import { t as $t } from '../lib/config';
import { Ev } from '../lib/motionEvent';
import { FixedFooter, FooterHost } from '../components/UI';
import { FieldRow } from '../components/FieldRow';
import { captionMissing } from '../lib/captionRule';
// Creation Studio — posts & quick stories with real photos, Vibe Lenses, location, tags, collab, sound tag and audience.
import { tabAlias } from '../lib/tabs';
import { takeHandOver } from '../lib/liveShot';
import { DualLayout, Pair, chosenLook, stillPair, takePair } from '../lib/dual';
import { MagicFilters } from '../components/MagicFilters';
import { opensGallery } from '../lib/simpleMake';
import { useSimple } from '../lib/simple';
import { frame as frameOf } from '../lib/touchLayers';
import { available } from '../lib/layerDoc';
import { problem } from '../lib/layers';
import { TouchBar, BinSpot, TouchLayers } from '../components/TouchLayers';
import React, { useEffect, useMemo, useState } from 'react';
import { SuggestBar } from '../components/SuggestBar';
import { MojiKeyButton, MojiKeyboard, useMojiField } from '../components/MojiKeyboard';
import { Mo } from '../lib/motionKit';
import { TrimBar } from '../components/TrimBar';
import { Celebrate } from '../lib/motion';
import { View, Text, Pressable, ScrollView, StyleSheet, Platform, useWindowDimensions, PanResponder } from 'react-native';
let webAck = false;  // #368: the Glow + website notice is confirmed once per app session
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, Row, Toggle, NotReady, useToast, Tag, Segmented } from '../components/UI';
import { nextMode, MODES } from '../lib/makeSwipe';
import { useLexLabel } from '../lib/lexicon';
import { LinearGradient } from 'expo-linear-gradient';
import { useSkyline } from '../theme/skylineHooks';
import { coverLook, COVER_TILE } from '../lib/coverLook';
import { appearanceMode, isDark } from '../theme/appearance';
import { skyMode } from '../theme/skylineMode';
import { Icon } from '../components/Icon';
import { offeredFor } from '../lib/lensFx';
import { readPreset, startSpeed, type Taken } from '../lib/editorPreset';
import { LENSES, Media } from '../components/Lens';
import { LookPicker, SwipeLooks } from '../components/LookPicker';
import { putArt } from '../lib/artTray';
import { trueLooksOn, useTrueLooks } from '../components/TrueLook';
import { nowKey } from '../lib/newLooks';
import { STRENGTHS, lensWith, recipeOf } from '../lib/recipe';
import { CATS as FCATS, rowOf, keyOf, type CatalogItem } from '../lib/filterCatalog';
import { MAX_BLINK, MAX_DROP, layerBody, postedLayers, type Layer } from '../lib/layers';
import { HINT, isHint } from '../lib/touchLayers';
import { lNew, lSet, lUndo, lRedo, lBegin, lEnd, sameList, canUndo, canRedo, type LHist, type EdLayer } from '../lib/layerDoc';
import { MagicPick } from '../components/MagicPick';
import { LayerEditor } from '../components/LayerEditor';
import { StyleLocks } from '../components/StyleLocks'; import { usable, type Lock } from '../lib/styleLockRule';
import { CanvasText } from '../components/CanvasText';
import { useLooksOn } from '../lib/config';
import { MediaTray } from '../components/MediaTray';
import { MoodPick } from '../components/MoodPick';
import { useMoods } from '../lib/useMoods';
import { moodFor } from '../lib/moodList';
import { AltTexts, useAltOn } from '../components/AltTexts';
import { DraftTools } from '../components/ProfilePostMore';
import { anyAlt, moved, newMedia, type Alts } from '../lib/imageAlt';
import { EditedMedia } from '../components/EditedMedia';
import { LocationPicker, MapPreview, PickedPlace } from '../components/LocationPicker';
import { pickMany, useMediaTray, toApiEdit, rotatedAr, isNoEdit } from '../lib/media';
import { applyCuts, cleanCuts, makeCutsOn, type Cut } from '../lib/makeCuts';
import { VideoClip, VideoEdit, Caption } from '../components/VideoClip';
import { HookRow, type HookPick } from '../components/HookRow'; import { withHook } from '../lib/hookTemplates';
import { useSocial } from '../store/useSocial';
import { LimitPick } from '../components/LimitedBlink';
import { limBody, limOf, type Lim } from '../lib/blinkLimit';
import { blinkAudience, draftHasChoice, BLINK_NOT_YET } from '../lib/blinkAudience';
import { call, online, useSession } from '../lib/api';
import { countFaces, shouldNudge } from '../lib/faceCount';
import { arrived, retryId } from '../lib/retryId';
import { uid } from '../lib/util';
import { enqueue, isNetworkError, useOutbox, discard as dropQueued } from '../lib/outbox'; import { queuedDraft } from '../lib/queuedDraft';
import { sendsInBack } from '../lib/backPost'; import { okToUploadNow } from '../lib/netWarn';
import { fileSize, uploadMedia } from '../lib/uploads';
import { ApiError } from '../lib/api';
import { WriteHelp } from '../components/WriteHelp';
import { useLimit, useDefaults, useFeature, useConfig, useSwitch } from '../lib/config';
import { AgeClosed, ageWords, useAgeClosed } from '../components/AgeClosed';
import { SnapCamera } from '../components/SnapCamera'; import { SnapReview, type SnapTool } from '../components/SnapReview'; import { handedIn, snapOn, snapView, type SnapMode } from '../lib/snapFirst';
import { TalkCardButton } from '../components/VoiceBits';
import { loadTags, saveTags } from '../lib/tagMemory';
import { addTag, offerTags, withTags } from '../lib/tagMemoryList';
import { captionMax } from '../lib/glowGaps';
import { DrawPad, type DrawStroke } from '../components/DrawPad'; import { CanvasDrawing } from '../components/CanvasDrawing'; import { toServer, drawingOn } from '../lib/drawPath';
import { useMyLockTiers } from '../lib/membersPosts'; import { offerMembers, membersBody } from '../lib/membersPostsRules';
import { TrialToggle, useTrialsOn } from './TrialVideos'; import { canTry } from '../lib/trialVideos';
import { Chosen, chosenBody, chosenFrom, chosenOn, chosenStop, NOBODY } from '../lib/chosenRules'; import { ChosenPicker } from '../components/ChosenPicker';
import { enabledVideoTypes, videoMaxSec, tooLong, fmtDur, type VideoType } from '../lib/videoTypes';
import * as DocumentPicker from 'expo-document-picker';
import { useAutosave, listDrafts, useLocalCopy, readLocal, clearLocal, worthOffering, stillHere, sameDraft, DEVICE, COMPOSE, type LocalDraft } from '../lib/drafts';
import { DualPhoto, schedulePresets, fmt } from './PostMedia';
import { useSoundPick } from '../store/useSoundPick';
import { useEngineValues } from '../lib/socialEngines';
import { MOVING, isMoving } from '../lib/movingWords';
import { moveName } from '../components/MovingWords';
import { DishPicker } from '../own/Dish';
import { NO_DISH, dishReady } from '../own/dishRules';
import { ProductTagPicker } from '../components/ProductTags';

const BGS = ['#6C3BFF', '#FF3D9A', '#FF8A3D', '#14B88D', '#0E1838', '#FFC23D'];
export { mediaUri };      // lives in lib/mediaUri: a feed that shows a picture doesn't need the Studio

// Photos AND videos go through the resumable /uploads flow (chunked, up to 1 GB, resumes after drops).
async function upload(localUri: string, mime = 'image/jpeg', onProgress?: (p: number) => void) {
  const isVid = mime.startsWith('video/'); const ext = isVid ? (mime.includes('quicktime') ? 'mov' : mime.includes('webm') ? 'webm' : 'mp4') : (mime.includes('png') ? 'png' : mime.includes('webp') ? 'webp' : 'jpg');
  try { return (await uploadMedia(localUri, mime, `${isVid ? 'clip' : 'photo'}.${ext}`, onProgress)).url; }
  catch (e: any) { if (e instanceof ApiError && e.status === 0) throw new Error('Network offline'); throw e; }
}

// A look changes the colours (and may shorten the clip, as its line says), never the speed: "Slow reveal" used to post people's videos at half
// speed (owner, 15 Dec 2026). Speed is only what the person taps under Speed.
const LOOKS = [
  { key: 'slowreveal', name: 'Slow reveal', lens: 'cinematic', maxSec: 10, hint: 'first 10 s, teal-orange grade' },
  { key: 'quickcut', name: 'Quick cut', lens: 'none', maxSec: 15, hint: 'first 15 s' },
  { key: 'goldenhour', name: 'Golden hour', lens: 'warm', maxSec: 0, hint: 'warm sunset grade' },
  { key: 'nightdrive', name: 'Night drive', lens: 'midnight', maxSec: 0, hint: 'deep night grade' },
  { key: 'oldreel', name: 'Old reel', lens: 'vintage', maxSec: 0, hint: 'faded film grade' },
  { key: 'festreel', name: 'Festival reel', lens: 'festival', maxSec: 15, hint: 'festive glow, first 15 s' },
];
export function NewPost({ navigation, route }: any) {
  const [tAspect, setTAspect] = useState<'1:1' | '4:5' | '16:9' | '9:16' | null>(null);  // #366 text-post crop preset
  const soundPick = useSoundPick(st => st.pick); const soundsOn = useFeature('sounds'); const [shopTags, setShopTags] = useState<string[]>([]); const [dish, setDish] = useState(NO_DISH);
  const cardsOn = useFeature('postCards'); const so = useSocial(); const isOnline = online(); const rulesOn = useSwitch('publishRules');   // R187 section 18 (OFF = today's behaviour)
  const [mode, setMode] = useState<'post' | 'thought' | 'story'>(route?.params?.mode ?? 'post');
  const [text, setText] = useState<string>(() => (typeof route?.params?.text === 'string' ? route.params.text.slice(0, route.params.aiMade === true || typeof route.params.mediaUrl === 'string' ? 2200 : 200) : '')); const [aiText, setAiText] = useState(route?.params?.aiMade === true);      // the post says so (features.aiLabels)
  const [lens, putLens] = useState<string>('none'); const trueOn = useTrueLooks(); const setLens = React.useCallback((k: string) => putLens(trueLooksOn() ? nowKey(k) : k), []);   // trueFilters: a draft, a template or a ready look that names a retired filter opens with its new one
  const [power, setPower] = useState(1); const [lh, setLh] = useState<LHist>(() => lNew([])); const layers = lh.now as unknown as Layer[];   // R187: the text/sticker list in a layerDoc history (undo/redo: setLh(lUndo) / setLh(lRedo))
  const setLayers = React.useCallback((v: Layer[] | ((a: Layer[]) => Layer[])) => setLh(h => lSet(h, (typeof v === 'function' ? v(h.now as unknown as Layer[]) : v) as unknown as EdLayer[])), []); const magic = React.useRef<Layer[]>([]); const looks = useLooksOn(); const drawn = lensWith(lens, { look: lens, strength: power }, looks); const [look, setLook] = useState<string | null>(null); const [hue, setHue] = useState(280); const [bg, setBg] = useState(BGS[0]);
  const coverInk = coverLook(hue, skyMode(appearanceMode('social'), isDark('social')));   // words on the colour cover follow the theme (owner 29 Dec)
  const longOn = useSwitch('longThoughts'); const capMax = captionMax(mode, longOn);   // L1146 long thoughts (OFF)
  const mf = useMojiField(text, v => { if (v.length <= capMax) setText(v); });   // emoji keyboard (features.emojiKeyboard, OFF)
  const presetRef = React.useRef<Taken>({});   // R171: read by the clip reset below, set where the preset is read
  const clearEditOn = !!useSound()[0]?.edit;   // the stronger noise choice (CleanVideo) takes the place of the old chip
  const [vEdit, setVEdit] = useState<VideoEdit>({ trimStart: 0, trimEnd: 0, speed: 1, captions: [] }); const [capText, setCapText] = useState(''); const [capAlign, setCapAlign] = useState<Caption['align']>('center'); const capMoves = useSwitch('captionStyles'); const { capStyles } = useEngineValues('captionStyles'); const capKinds = [...(['pop', 'clean', 'neon'] as const), ...(capMoves ? MOVING.filter(k => capStyles.includes(k)) : [])]; const [capStyle, setCapStyle] = useState<Caption['style']>('pop'); const [capAt, setCapAt] = useState(0); const [moodPicked, setMood] = useState<string | null>(null); const moods = useMoods(), simpleMood = useSimple(), mood = simpleMood && !moodPicked ? '' : moodFor(moods, moodPicked ?? 'Happy');
  const linksOn = useSwitch('postLinks'); const [webLink, setWebLink] = useState('');   // owner 21 Dec (next phase): a website on the post, OFF
  const [place, setPlace] = useState(''); const [coords, setCoords] = useState<{ lat: number; lng: number } | null>(null); const [locOpen, setLocOpen] = useState(false);
  const [collab, setCollab] = useState(''); const [sound, setSound] = useState<string | null>(null); const [audience, setAudience] = useState<'public' | 'circle' | 'quiet' | 'members' | 'chosen'>('public'); const [chosen, setChosen] = useState<Chosen>(NOBODY); const [minTier, setMinTier] = useState<string | null>(null); /* R105: 'members' only with both levels on */ const [heldChoice, setHeldChoice] = useState(false);   // a draft said "only these people": not sent until it is chosen again
  const choose = (a: typeof audience) => { setAudience(a); setHeldChoice(false); };
  const myTiers = useMyLockTiers(); const membersOk = useConfig(s => offerMembers(s.cfg.features as any, myTiers));   // R105 (OFF)
  useEffect(() => { if (audience === 'members' && (!membersOk || mode === 'story')) setAudience('circle'); }, [audience, membersOk, mode]);   // never posts to members when it's off
  const [hours, setHours] = useState(24); const limOn = useSwitch('blinkLimits'); const [lim, setLim] = useState<Lim | null>(null); const [pollQ, setPollQ] = useState(''); const [pollO, setPollO] = useState(''); const [quizRight, setQuizRight] = useState<string | null>(null); const [quizWhy, setQuizWhy] = useState(''); const [toChat, setToChat] = useState(false); const [busy, setBusy] = useState(false); const [prog, setProg] = useState<number | null>(null);
  const [schedAt, setSchedAt] = useState<number | null>(null);
  const chainOf: string | undefined = route?.params?.chainOf; const chainsOn = useFeature('blinkChains'); const [chainOpen, setChainOpen] = useState(false);
  const canvasOn = useFeature('canvasPosts'); const [capOn, setCapOn] = useState(false); const [canvasCap, setCanvasCap] = useState(''); const [capColor, setCapColor] = useState('#FFFFFF');
  const [canvasAudio, setCanvasAudio] = useState<{ uri: string; name: string; mime: string } | null>(null);
  const maxPhotos = useLimit('maxPhotosPerPost', 10); const schedMax = useLimit('scheduleMaxDays', 30);
  // V7 media: one tray for every Drop/Blink — multi-select photo+video, camera, per-item edit (size/crop/filter/light),
  // reorder, replace, remove, upload progress + retry. A Drop holds up to maxPhotos; each Blink item becomes its own Blink.
  const backOn = useConfig(c => (c.cfg.features as any).postBackground === true); const oneTap = useConfig(c => (c.cfg.features as any).makeOneTap === true); const cutsOn = useConfig(c => makeCutsOn(c.cfg.features)); const toolsOn = useConfig(c => (c.cfg.features as any).videoTools === true); const [cuts, setCuts] = useState<Cut[]>([]); const [cutFrom, setCutFrom] = useState(''); const [cutTo, setCutTo] = useState(''); const camOn = useConfig(c => (c.cfg.features as any).makeCamera === true);
  const tray = useMediaTray(mode === 'thought' ? 0 : mode === 'story' ? 10 : maxPhotos); const darkroomOn = useFeature('darkroom'); const altOn = useAltOn(); const [alts, setAlts] = useState<Alts>({});
  const dropOn = useFeature('webDragDrop');      // LoopVib web (vl9): files dropped on the window
  useEffect(() => { if (dropOn && route?.params?.dropped) { const d = takeDropped(); if (d.length) tray.add(d); } }, [route?.params?.dropped]);   // eslint-disable-line react-hooks/exhaustive-deps
  const first = tray.items[0];
  const mediaHelpersOn = useConfig(x => x.cfg.features.mediaHelpers === true);   // R71 area 12 (vibeloop2 e2fc1708), OFF
  const local = first ? { uri: first.file.uri, mime: first.file.mime, kind: first.file.kind, duration: first.file.durationSec ?? 0 } : null;
  const extra = tray.items.slice(1).map(x => ({ uri: x.file.uri, mime: x.file.mime, kind: x.file.kind }));
  useEffect(() => { const d = first?.file.durationSec ?? 0; setVEdit(v => ({ trimStart: 0, trimEnd: d, speed: startSpeed(presetRef.current, first?.file.kind), captions: [], coverAt: undefined, ...(v.voice ? { voice: v.voice } : {}) })); }, [first?.id]);
  const snap = useConfig(c => snapOn(c.cfg.features)); const liveOn = useConfig(c => (c.cfg.screens as any)?.Live !== false); const [snapAll, setSnapAll] = useState(false), [snapWords, setSnapWords] = useState(false), [snapClip, setSnapClip] = useState(false), [snapLooks, setSnapLooks] = useState(false), [snapSug, setSnapSug] = useState(false); const lastShot = React.useRef<'post' | 'story'>(route?.params?.mode === 'story' ? 'story' : 'post');   // camera first (features.snapFirst, OFF)
  const simple = useSimple(); const [open, setOpen] = useState<'edit' | 'more' | null>(null); const [tool, setTool] = useState<string | null>(null);   // simple LoopVib (OFF): one share page; a short list of tools, one open at a time, each opening under its list. What was set in a closed one still counts
  const adv = (k: string) => !simple || tool === k;
  // Owner, 15 Dec 2026: the tools sit in one row right under the picture; while one is open, only its own choices stand below it.
  const volOn = useConfig(c => (c.cfg.features as any).postVolume === true) && mode === 'post'; const [hear, setHear] = useState(true); const QUICK = ['sound', 'looks', 'video', 'layers', 'draw']; const quick = simple && !!tool && QUICK.includes(tool);
  const tools = (which: 'edit' | 'more', icon: 'wand' | 'gear', title: string, list: [string, string, boolean][]) => !simple ? null : <Card style={{ marginTop: S.md, marginBottom: S.sm }}>
    <Row icon={icon} title={title} sub={list.filter(x => x[2]).map(x => x[1]).join(', ')} onPress={() => { setTool(null); setOpen(o => (o === which ? null : which)); }} />
    {open === which ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{list.filter(x => x[2]).map(([k, label]) => <Chip key={k} label={label} active={tool === k} onPress={() => setTool(x => (x === k ? null : k))} />)}</View> : null}
  </Card>;
  const { toast, show } = useToast(); const shutAge = useAgeClosed(mode === 'story');
  const trialsOn = useTrialsOn(), [trial, setTrial] = useState(false);
  const chosenOk = useConfig(s => chosenOn(s.cfg.features as any, mode === 'story' ? 'blink' : first?.file.kind === 'video' || tray.items.some(i => i.file.kind === 'video') ? 'video' : 'drop'));      // all OFF
  // #103: a one-off celebration for someone's very first Drop
  const [party, setParty] = useState(false); const firstRef = React.useRef(!so.posts.some((p: any) => p.mine || p.by === 'me'));
  // Draftbox: autosave to the server so the draft follows you to another device (features.drafts). Media stays local.
  const restore = (b: any) => { if (Array.isArray(b.layers)) setLayers(b.layers as Layer[]); setAiText(b.ai === true); if (b.mode) setMode(b.mode); setText(b.text ?? ''); setLens(b.lens ?? 'none'); setPower(typeof b.power === 'number' ? b.power : 1); setVEdit(v => ({ ...v, voice: voiceOf(b) ?? v.voice })); if (b.hue != null) setHue(b.hue); if (b.bg) setBg(b.bg); setPlace(b.place ?? '');
    setCollab(b.collab ?? ''); setSound(b.sound ?? null); setHeldChoice(draftHasChoice(b)); if (b.audience === 'public' || b.audience === 'circle' || b.audience === 'quiet') setAudience(b.audience); else if (b.audience === 'chosen') { setAudience('chosen'); setChosen(chosenFrom(b.chosen)); } else if (b.audience) setAudience('circle'); if (b.hours) setHours(b.hours); setLim(limOf(b.lim)); setPollQ(b.pollQ ?? ''); setPollO(b.pollO ?? ''); setQuizRight(b.quizRight ?? null); setQuizWhy(b.quizWhy ?? ''); setSchedAt(b.schedAt ?? null); };
  const draftBody = { mode, text, lens, ...(layers.some(l => !isHint(l)) ? { layers: layers.filter(l => !isHint(l)) } : {}),   // R187: the draft keeps the layers, with their draft-only name and hidden
  ...(looks && power < 1 ? { power } : {}), ...(voiceOf(vEdit) ? { voice: vEdit.voice } : {}), hue, bg, place, collab, sound, audience, ...(audience === 'chosen' ? { chosen } : {}), hours, ...(lim ? { lim } : {}), pollQ, pollO, ...(quizRight ? { quizRight, quizWhy } : {}), schedAt, ...(heldChoice ? { held: true } : {}), ...(aiText ? { ai: true } : {}) };
  // Opening a saved draft: don't autosave over it until it has loaded (a failed load shows a retry instead of an empty composer).
  const [draftLoad, setDraftLoad] = useState<'idle' | 'loading' | 'failed'>(route?.params?.draftId ? 'loading' : 'idle');
  const savedOnce = React.useRef(false);   // the draft saves itself after every pause: the motion plays for the first time only
  const swipeOn = useConfig(c => (c.cfg.features as any).makeSwipe === true);   // owner 13 Dec: swipe between Drop, Thought and Blink; quieter header (OFF = today)
  const narrow = useWindowDimensions().width < 400 || swipeOn;   // R187: header actions icon-only on small phones (and always with the swipe layout)
  const modeRef = React.useRef(mode); modeRef.current = mode;
  const skyG = useSkyline('glow'); const skyGrad = swipeOn ? skyG : null;   // vl2 13 Dec: the default Thought ground is the Skyline accent gradient
  useEffect(() => { if (swipeOn) navigation.setOptions?.({ gestureEnabled: false, fullScreenGestureEnabled: false }); }, [swipeOn]);   // vl9 sim 13 Dec: the stack's back swipe beat the right swipe and closed Make; the back button still closes it
  const lxDrop = useLexLabel($t('app.screens.Studio.drop', 'Drop')), lxThought = useLexLabel($t('app.screens.Studio.thought', 'Thought')), lxBlink = useLexLabel($t('app.screens.Studio.blink', 'Blink')), lxTints = useLexLabel('Tints');   // plain names under Skyline (Blink → Today, Tints → Looks)
  const swipe = React.useMemo(() => PanResponder.create({   // a clear sideways swipe on the canvas moves to the next / previous kind; taps and vertical scrolls pass through
    onMoveShouldSetPanResponderCapture: (_, g) => Math.abs(g.dx) > 24 && Math.abs(g.dx) > Math.abs(g.dy) * 2,
    onPanResponderTerminationRequest: () => false,
    onPanResponderRelease: (_, g) => { const n = nextMode(modeRef.current, g.dx); if (n !== modeRef.current) setMode(n); },
  }), []);
  const draftsOn = useFeature('drafts'); const draft = useAutosave(mode, draftBody, draftLoad === 'idle' && !!(text.trim() || pollQ.trim()), route?.params?.draftId, d => { restore(d.body); show($t('app.screens.Studio.draft_newer_copy', 'This draft was edited on another device — showing the newer copy'), 'err'); });
  if (draft.state === 'saved') savedOnce.current = true;
  // UX gap 18: opened from the Outbox ("Open draft"). The queued copy goes only once this one has gone out (or waits in its place), so backing out loses nothing.
  const queuedId = React.useRef<string | null>(null); const sent = () => { draft.discard(); replaced(); }; const replaced = () => { if (queuedId.current) dropQueued(queuedId.current); queuedId.current = null; };
  // R187 section 17: a copy on the device (features.draftsRecovery), so a draft survives a close, a crash or a restart, offline too.
  const localOn = useLocalCopy(COMPOSE, draftBody, tray.items.map(i => ({ uri: i.file.uri, kind: i.file.kind, mime: i.file.mime })), draftLoad === 'idle' && !!(text.trim() || pollQ.trim() || tray.items.length), draft.draftId);
  const [offer, setOffer] = useState<LocalDraft | null>(null); const [asked, setAsked] = useState(false);   // asked: the phone was looked through for an unfinished draft
  useEffect(() => { if (!localOn) { setAsked(true); return; } if (route?.params?.draftId || route?.params?.captured || route?.params?.camera || route?.params?.fromHush || route?.params?.fromTeaser || route?.params?.preset || route?.params?.queued) { setAsked(true); return; }      // opened with something in it: never restored over
    readLocal(COMPOSE).then(d => { if (worthOffering(d, Date.now())) setOffer(d); else if (d) clearLocal(COMPOSE); }).catch(() => {}).finally(() => setAsked(true)); }, [localOn]);
  const fromGallery = (allow: 'all' | 'videos') => pickMany('gallery', { allow, max: allow === 'videos' ? 1 : mode === 'story' ? 10 : maxPhotos }).then(f => { if (f.length) tray.add(f); }).catch((e: any) => show(e.message, 'err'));
  const pickedOnce = React.useRef(false);
  useEffect(() => { if (!simple || !asked || pickedOnce.current) return; const w = snap ? null : opensGallery(route?.params, { media: tray.items.length, text, offer: !!offer }); pickedOnce.current = true; if (w) void fromGallery(w); }, [simple, asked]);
  const takeOffer = async () => { const d = offer; setOffer(null); if (!d) return;
    if (d.draftId && draftsOn && online()) { const r = await Promise.race([listDrafts().catch(() => null), new Promise<null>(ok => setTimeout(() => ok(null), 1500))]); const was = r ? sameDraft(d, r.items, DEVICE) : null; if (was) draft.adopt(was.id, was.version); }      // the same draft goes on, not a second one
    await bringBack(d.body, d.media ?? []); };
  const bringBack = async (body: any, media: LocalDraft['media']) => { const { kept, gone } = await stillHere(media); restore(body);
    if (kept.length) tray.add(kept.map(m => ({ uri: m.uri, kind: m.kind === 'video' ? 'video' : 'image', mime: m.mime ?? (m.kind === 'video' ? 'video/mp4' : 'image/jpeg'), name: m.uri.split('/').pop() ?? 'media' }) as any));
    if (gone) show(gone === 1 ? 'One photo or video is no longer on this phone, so it was left out' : `${gone} photos or videos are no longer on this phone, so they were left out`, 'err'); };
  const loadDraft = () => { const id = route?.params?.draftId; if (!id) return; if (!online()) { setDraftLoad('failed'); return; } setDraftLoad('loading');
    listDrafts().then(async r => { const d = r.items.find(x => x.id === id); if (d) { const own = localOn ? await readLocal(COMPOSE) : null; draft.setVersion(d.version);
      if (own && own.draftId === id && own.media?.length) await bringBack(d.body, own.media); else restore(d.body); }      // its photos are still on this phone: they come back too
      setDraftLoad('idle'); })
      .catch((e: any) => { setDraftLoad('failed'); show($t('app.screens.Studio.draft_open_failed', "Couldn't open your draft: {why}").replace('{why}', e?.message ?? $t('app.screens.Studio.try_again_lower', 'try again')), 'err'); }); };
  useEffect(loadDraft, [route?.params?.draftId]);
  useEffect(() => { const it = route?.params?.queued && useOutbox.getState().items.find(x => x.id === route.params.queued && x.account === useSession.getState().activeId); if (!it) return;
    const q = queuedDraft(it); queuedId.current = it.id; if (q.link) setWebLink(q.link); bringBack(q.body, q.media as LocalDraft['media']); }, [route?.params?.queued]);   // eslint-disable-line react-hooks/exhaustive-deps
  // Quiet Share is a Drop-only audience; a Blink is either public or Circle, so never let 'quiet' fall through to public.
  useEffect(() => { if (mode === 'story' && audience === 'quiet') setAudience('circle'); }, [mode, audience]);
  // Quick photo (Vibe Tap / CAT10K M094.A03): open straight into the camera once.
  useEffect(() => { const c = route?.params?.captured; if (Array.isArray(c) && c.length) { tray.add(c); const l = route?.params?.lens; if (typeof l === 'string' && l) setLens(l); if (route.params.mode === 'story') setMode('story'); navigation.setParams({ captured: undefined, lens: undefined, mode: undefined }); } }, [route?.params?.captured]);   // R171: what the Make camera took
  useEffect(() => { const m = handedOn(route?.params?.mediaUrl, mediaUri); if (!m) return; tray.appendRemote([m]); navigation.setParams({ mediaUrl: undefined }); }, [route?.params?.mediaUrl]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { const us = route?.params?.mediaUrls; if (!Array.isArray(us) || !us.length) return; const ms = us.map(u => handedOn(u, mediaUri)).filter(Boolean) as NonNullable<ReturnType<typeof handedOn>>[]; if (ms.length) tray.appendRemote(ms); navigation.setParams({ mediaUrls: undefined }); }, [route?.params?.mediaUrls]);   // eslint-disable-line react-hooks/exhaustive-deps   // RAJI series: every card of a carousel, already on the server   // eslint-disable-line react-hooks/exhaustive-deps   // "In a post": a picture or film that is on the server already
  // 21 Dec (vibeloop8): "Use this layout" from a post (postTemplate, OFF) and the person's brand colours in the caption picker (brandKit, OFF).
  useEffect(() => { const t = route?.params?.template; if (!t || typeof t !== 'object') return; if (typeof t.lens === 'string' && t.lens) setLens(t.lens); if (typeof t.hue === 'number') setHue(t.hue);
    if (typeof t.caption?.color === 'string') { setCapColor(t.caption.color); setCapOn(true); } navigation.setParams({ template: undefined }); }, [route?.params?.template]);   // eslint-disable-line react-hooks/exhaustive-deps
  const brandOn = useFeature('brandKit'); const [brand, setBrand] = useState<string[]>([]);
  useEffect(() => { if (brandOn) call<{ colours: string[] }>('GET', '/me/brand-kit').then(r => setBrand((r.colours ?? []).filter(c => /^#[0-9A-Fa-f]{6}$/.test(c)).slice(0, 6))).catch(() => setBrand([])); }, [brandOn]);
  useEffect(() => { const l = route?.params?.petLook; if (typeof l === 'string' && l) { setLens(l); navigation.setParams({ petLook: undefined }); } }, [route?.params?.petLook]);   // vl10 Pets magic looks: open Make with a look chosen
  useEffect(() => { if (route?.params?.camera && !snap) pickMany('camera', { allow: 'all' }).then(f => { if (f.length) tray.add(f); }).catch(e => show(e.message, 'err')); }, []);
  const frameIds = React.useRef<Record<string, string>>({}); const frameId = (k: string) => (frameIds.current[k] ??= uid('s'));
  const postVidMax = useLimit('postVideoMaxSec', 60); const blinkVidMax = useLimit('blinkVideoMaxSec', 60); const blinkMax = useLimit('blinkHours', 24); const glow = useDefaults()?.glow; const schedOn = glow?.schedulePosts !== false;
  const tryOk = canTry(trialsOn && !chainOf, { story: mode === 'story', kind: local?.kind, many: tray.items.length > 1, audience, planned: !!schedAt, collab, online: isOnline });
  const [videoType, setVideoType] = useState<VideoType | null>(null); const limits = useConfig(s => s.cfg.limits); const vTypes = enabledVideoTypes(glow?.videoTypes);
  useEffect(() => { if (videoType && !vTypes.some(t => t.key === videoType)) setVideoType(null); }, [videoType, vTypes.length]);
  const timelineOn = useConfig(x => x.cfg.features.videoTimeline === true);   // R49 (OFF)
  const hooksOn = useConfig(x => (x.cfg.features as any).hookTemplates === true); const [hook, setHook] = useState<HookPick | null>(null);   // L1101 Hook 3 (OFF)
  const pickHook = (p: HookPick | null) => { setHook(p); setVEdit(v => ({ ...v, captions: withHook(v.captions, p?.text ?? '', v.trimStart, p?.tpl ?? { style: 'reveal' }) })); };
  const vidMax = mode === 'story' ? blinkVidMax : videoMaxSec(videoType, limits, postVidMax); const hashOn = glow?.hashtags !== false; const mentOn = glow?.mentions !== false;
  const lenses = useMemo(() => (Array.isArray(glow?.lenses) ? LENSES.filter(l => l.key === 'none' || glow!.lenses.includes(l.key)) : LENSES), [glow?.lenses]);
  // R171 "Use as template" (features.flicksTemplate, OFF): the preset's look and speed are where editing starts; the person changes them as usual.
  const templateOn = useConfig(c => (c.cfg.features as any).flicksTemplate === true);
  const preset = useMemo(() => (templateOn ? readPreset(route?.params?.preset, lenses.map(l => l.key)) : {}), [templateOn, route?.params?.preset, lenses]);
  presetRef.current = preset;
  const lookTaken = React.useRef<unknown>(null);   // once per template: a look the person picks afterwards is never overwritten
  useEffect(() => { const from = route?.params?.preset; if (!preset.lens || lookTaken.current === from || !offeredFor(preset.lens, local?.kind)) return; lookTaken.current = from; setLens(preset.lens); setPower(1); }, [preset.lens, local?.kind]);   // a photo-only look never lands on a video
  const catOn = useConfig(x => x.cfg.features.filterCatalog === true); const catKind = local?.kind === 'video' ? 'video' : 'photo';
  const [catalog, setCatalog] = useState<{ items: CatalogItem[]; hidden: string[]; categories: string[] } | null>(null); const [fcat, setFcat] = useState<string | null>(null);
  useEffect(() => { if (!catOn || !online()) { setCatalog(null); return; } let live = true; call<any>('GET', `/filters?kind=${catKind}`).then(r => { if (live) setCatalog(r); }).catch(() => { if (live) setCatalog(null); }); return () => { live = false; }; }, [catOn, catKind]);
  const catRow = useMemo(() => catalog ? rowOf(catalog.items, catalog.hidden, fcat).filter(x => !x.lens || x.lens === 'none' || lenses.some(l => l.key === x.lens)).map(x => ({ key: keyOf(x), name: x.lens ? (LENSES.find(l => l.key === x.lens)?.name ?? x.name) : x.name })) : null, [catalog, fcat, lenses]);
  const hourOpts = [1, 6, 12, 24].filter(h => h <= blinkMax); const hoursOk = hourOpts.includes(hours) ? hours : (hourOpts[hourOpts.length - 1] ?? 1); const limCan = !!local && !chainOf && !chainOpen;   // a look limit needs a photo or video, and no chain
  const tags = useMemo(() => Array.from(new Set((text.match(/[#@][\w.]{2,30}/g) ?? []).map(t => t.toLowerCase()))).filter(t => (t.startsWith('#') ? hashOn : mentOn)), [text, hashOn, mentOn]);
  // L1633 hashtag memory (features.tagMemory, OFF): the hashtags this person used before, kept on this phone, offered again
  const tagMemOn = useSwitch('tagMemory') && hashOn; const tagAccount = useSession(x => x.activeId); const [myTags, setMyTags] = useState<string[]>([]);
  useEffect(() => { if (!tagMemOn) return; let live = true; loadTags(tagAccount).then(l => { if (live) setMyTags(l); }); return () => { live = false; }; }, [tagAccount, tagMemOn]);
  const tagOffer = tagMemOn ? offerTags(myTags, text).slice(0, 8) : [];
  // Owner 12 Dec (c): hashtag and caption ideas from our server, rule-based (features.reelSuggest, OFF); asked only when tapped
  const faceNudgeOn = useSwitch('faceTagNudge') && mentOn; const [faces, setFaces] = useState<number | null>(null);
  useEffect(() => { setFaces(faceNudgeOn && local?.kind === 'image' && local.uri ? countFaces(local.uri) : null); }, [faceNudgeOn, local?.uri, local?.kind]);
  const sugOn = useSwitch('reelSuggest'); const [sug, setSug] = useState<{ hashtags: string[]; captions: string[] } | null>(null);
  const askSug = () => { call<{ hashtags: string[]; captions: string[] }>('POST', '/studio/suggest', { text }).then(setSug).catch(e => { setSnapSug(false); show(e.message, 'err'); }); };

  // A cinema look, and a campaign's saved style (StyleLocks, features.creatorTools OFF)
  const looksNow = LOOKS.filter(lk => lk.lens === 'none' || lenses.some(l => l.key === lk.lens)); const [styleColor, setStyleColor] = useState('');
  const takeLook = (lk: typeof LOOKS[number]) => { const d = local?.duration || 15; setLook(lk.key); setLens(lk.lens); setPower(1); setVEdit(v => ({ ...v, trimStart: 0, trimEnd: lk.maxSec ? Math.min(d, lk.maxSec) : d })); };
  const styleNow: Lock = { lens, look: local?.kind === 'video' ? look ?? '' : '', font: capStyle ?? '', color: layers.find(l => l.kind === 'text')?.color ?? styleColor };
  const takeStyle = (l: Lock) => {
    const u = usable(l, { lenses: lenses.filter(x => offeredFor(x.key, local?.kind)).map(x => x.key), looks: local?.kind === 'video' ? looksNow.map(x => x.key) : [], fonts: capKinds });
    const lk = looksNow.find(x => x.key === u.look);
    // The person's own trim stays; a look with a longest length only shortens it. The speed is theirs too.
    setLook(lk?.key ?? null);
    if (lk) { setLens(lk.lens); setPower(1); setVEdit(v => ({ ...v, trimEnd: lk.maxSec ? Math.min(v.trimEnd || local?.duration || lk.maxSec, v.trimStart + lk.maxSec) : v.trimEnd })); }
    if (u.lens) { setLens(u.lens); setPower(1); }
    if (u.font) { const style = u.font as Caption['style']; setCapStyle(style); setVEdit(v => ({ ...v, captions: v.captions.map(c => ({ ...c, style })) })); }
    if (u.color) { const color = u.color; setStyleColor(color); setCapColor(color); setLayers(a => a.map(x => (x.kind === 'text' ? { ...x, color } : x))); }
  };

  // Text and stickers: on a Blink, or on a Drop with one photo (where its card draws them)
  const textOk = looks && (mode === 'story' ? true : mode === 'post' && darkroomOn && tray.items.length === 1 && local?.kind === 'image');
  const [drawing, setDrawing] = useState<DrawStroke[]>([]); const drawFeat = useConfig(c => drawingOn(c.cfg.features as any)); const drawOk = mode === 'post' && drawFeat && tray.items.length === 1 && local?.kind === 'image';   // R90 drawing = server Darkroom canvas.drawing
  // Touch first: the fingers work on the photo in its own shape. Needs the one placement rule on the server (exportLayers), so the saved photo is the same.
  const touch = useConfig(c => available(c.cfg.features as any)) && textOk && !!local; const [tAt, setTAt] = useState(-1); const [tEdit, setTEdit] = useState(false); const held = useState<string[]>([]); const win = useWindowDimensions();
  const apiEdit = first && !isNoEdit(first.edit) ? toApiEdit(first.edit, first.file.width, first.file.height) : null;
  const tf = frameOf(mode === 'story' ? win.width / win.height : apiEdit ? ((apiEdit.crop?.w ?? 1) * (apiEdit.srcAr ?? 1)) / (apiEdit.crop?.h ?? 1) : first?.file.width && first.file.height ? first.file.width / first.file.height : null, win.width - 2 * (S.lg + 4));
  const fit = useState<{ current: (l: EdLayer) => EdLayer }>(() => ({ current: l => l }))[0]; const [bin, setBin] = useState<boolean | null>(null);
  // Typing one text is one undo step; a text nobody typed in goes away again.
  const tidy = (h: LHist): LHist => (h.now.some(l => isHint(l as unknown as Layer)) ? { ...h, now: h.now.filter(l => !isHint(l as unknown as Layer)) } : h);
  const undo = () => { setTEdit(false); setLh(h => { const c = tidy(h); return h.live && sameList(c.start ?? c.now, c.now) ? lEnd(c) : lUndo(c); }); };
  React.useEffect(() => { if (tEdit) { setLh(lBegin); return; } const k = layers.findIndex(isHint); if (k >= 0) setTAt(a => (a === k ? -1 : a > k ? a - 1 : a)); setLh(h => lEnd(tidy(h))); }, [tEdit]);
  const addWords = () => { const no = problem(layers, { kind: 'text', value: 'Aa', x: 0.5, y: 0.5 }, { max: mode === 'story' ? MAX_BLINK : MAX_DROP, teenPublic: false }); if (no) return show(no, 'err'); if (tEdit && isHint(layers[tAt])) return; setLh(lBegin); setLayers(v => [...v, { kind: 'text', value: $t("app.screens.Studio.your_text", "Your text") + HINT, x: 0.5, y: 0.5 }]); setTAt(layers.length); setTEdit(true); };
  const touchOn = touch ? <TouchLayers list={layers} onChange={setLayers} w={tf.w} h={tf.h} at={tAt} setAt={i => { setTAt(i); setTEdit(false); }} onUndo={undo} onBin={setBin} fit={fit} locked={held[0]} onEdit={() => setTEdit(true)} onSize={l => setLh(h => ({ ...h, now: h.now.map(x => (x.id === l.id && x.value === l.value ? l : x)) }))} /> : null;
  const blinkLayers = mode === 'story' && textOk && layers.length ? { layers: postedLayers(layers).map(layerBody) } : {};
  // Dual camera (features.dualCamera, OFF): two photos shown as one picture
  const dualOn = useConfig(c => c.cfg.features.dualCamera === true); const [pair, setPair] = useState<Pair | null>(null); const fromDual = route?.params?.fromDual;
  const nowThenOn = useConfig(c => (c.cfg.features as any).nowThen === true); const [ntA, setNtA] = useState(''); const [ntB, setNtB] = useState('');
  const frameOn = useConfig(c => c.cfg.features.dualFrame === true); const [frame, setFrame] = useState<DualLayout | null>(null);   // two picked photos as one picture (OFF)
  const twoPhotos = frameOn && mode === 'post' && isOnline && tray.items.length === 2 && tray.items.every(x => x.file.kind === 'image');
  useEffect(() => {
    if (!fromDual) return; const p = takePair(); if (!p) return; setMode('post');
    if (tray.current().length) show($t('app.screens.Studio.two_photos_added', 'Added as two photos. Remove the others to show them as one picture.'));
    tray.add(p.map((uri, i) => ({ uri, name: i ? 'front.jpg' : 'back.jpg', mime: 'image/jpeg', size: 0, kind: 'image' as const }))); setPair(p); setFrame('corner');
  }, [fromDual]);
  /** Parts that are added after the Drop itself was posted: the offline queue can't send them, so such a Drop stays in the composer instead of going out without them. */
  const afterPost = () => (darkroomOn && !!tray.apiEdits()) || (textOk && layers.length > 0) || (drawOk && drawing.length > 0) || (canvasOn && (!!canvasAudio || (capOn && !!canvasCap.trim()))) || shopTags.length > 0 || !!dishReady(dish) || (frameOn ? twoPhotos && !!frame : dualOn && !!stillPair(pair, tray.current()));
  const applyDual = async (p: any) => {
    const layout = frameOn ? (twoPhotos ? frame : null) : dualOn && mode === 'post' && stillPair(pair, tray.current()) ? 'corner' : null; if (!layout) return p;
    try { return await call<any>('PUT', `/posts/${p.id}/dual`, { layout, ...(layout === 'corner' && chosenLook() ? { look: chosenLook() } : {}), ...(nowThenOn && layout !== 'corner' && ntA.trim() && ntB.trim() ? { labels: [ntA.trim(), ntB.trim()] } : {}) }); } catch { show($t('app.screens.Studio.posted_two_photos', 'Posted, but as two separate photos'), 'err'); return p; }
  };
  // Darkroom: per-item edits are saved on the Drop after it exists (a failure never loses the Drop).
  const applyEdits = async (p: any) => {
    const photos = darkroomOn ? tray.apiEdits() : null; const onIt = textOk ? postedLayers(layers) : [];  /* hidden layers left out BEFORE the empty check, so all-hidden never sends stickers: [] */ const drawn = drawOk ? toServer(drawing) : []; if (!photos && !onIt.length && !drawn.length) return p;
    try { return await call<any>('PUT', `/posts/${p.id}/canvas`, { ...(photos ? { photos } : {}), ...(onIt.length ? { stickers: onIt.map(layerBody) } : {}), ...(drawn.length ? { drawing: drawn } : {}) }); } catch (e: any) { show($t('app.screens.Studio.posted_but_failed', 'Posted, but the {what} failed: {why}').replace('{what}', photos ? $t('app.screens.Studio.photo_edits', 'photo edits') : $t('app.screens.Studio.text_and_stickers', 'text and stickers')).replace('{why}', e.message), 'err'); return p; }
  };
  // Canvas post: after the Drop exists, add its layers (audio track + styled caption). A failed layer never loses the Drop.
  const applyCanvas = async (p: any) => {
    if (!canvasOn || (!canvasAudio && !(capOn && canvasCap.trim()))) return p;
    try {
      const audio = canvasAudio ? { url: await upload(canvasAudio.uri, canvasAudio.mime), title: canvasAudio.name.replace(/\.[^.]+$/, '').slice(0, 60) } : undefined;
      return await call<any>('PUT', `/posts/${p.id}/canvas`, { audio, caption: capOn && canvasCap.trim() ? { text: canvasCap.trim(), color: capColor, y: 0.5 } : undefined });
    } catch (e: any) { show($t('app.screens.Studio.posted_but_failed', 'Posted, but the {what} failed: {why}').replace('{what}', $t('app.screens.Studio.canvas_layer', 'Canvas layer')).replace('{why}', e.message), 'err'); return p; }
  };
  // Shopping tags go on last: the Canvas/Darkroom calls rebuild canvas, so tagging after them keeps the tags (#118).
  const applyShopTags = async (p0: any) => {
    let p = p0; const d = dishReady(dish);
    if (d) { try { await call('PUT', `/posts/${p.id}/dish`, d); p = { ...p, canvas: { ...(p.canvas ?? {}), dish: d } }; } catch (e: any) { show($t('app.screens.Studio.posted_but_failed', 'Posted, but the {what} failed: {why}').replace('{what}', $t('app.screens.Studio.dish_part', 'dish')).replace('{why}', e.message), 'err'); } }
    if (!shopTags.length) return p;
    try { await call('PUT', `/posts/${p.id}/products`, { productIds: shopTags }); return { ...p, canvas: { ...(p.canvas ?? {}), products: shopTags } }; }
    catch (e: any) { show($t('app.screens.Studio.posted_but_failed', 'Posted, but the {what} failed: {why}').replace('{what}', $t('app.screens.Studio.product_tags', 'product tags')).replace('{why}', e.message), 'err'); return p; }
  };
  // #368 one tap to Glow + website: public Drops are also shown on the LoopVib website, so publishing public asks once
  // (and every time for a copy of your own Hush media). Circle / Quiet stay in the app.
  const fromHush = route?.params?.fromHush as { url: string; kind: 'image' | 'video' } | undefined;
  const fromTeaser = route?.params?.fromTeaser as { url: string } | undefined;   // L1384: a teaser made from your own video's highlights (already your upload)
  useEffect(() => { if (typeof fromTeaser?.url === 'string' && /^\/media\/[\w.-]+$/.test(fromTeaser.url)) { tray.addRemote([{ url: fromTeaser.url, uri: useSession.getState().apiUrl + fromTeaser.url, kind: 'video' }]); setMode('post'); } }, [fromTeaser?.url]);
  useEffect(() => { if (fromHush?.url) { tray.addRemote([{ url: fromHush.url, uri: useSession.getState().apiUrl + fromHush.url, kind: fromHush.kind }]); setMode('post'); setAudience('public'); } }, [fromHush?.url]);
  // Live Lens "Use for a Drop": the photo on that screen, with its magic look or lens
  const fromLens = route?.params?.fromLens;
  useEffect(() => {
    if (!fromLens) return; const p = takeHandOver(); if (!p) return;
    const file = { uri: p.uri, name: 'photo.jpg', mime: 'image/jpeg', size: 0, kind: 'image' as const };
    setMode('post'); tray.add([file]); const it = tray.current().find(x => x.file === file);
    if (!it) return show($t('app.screens.Studio.create_full', 'Your photo could not be added: Create is full'), 'err');
    if (p.magicUrl) tray.swapRemote(it, p.magicUrl, useSession.getState().apiUrl + p.magicUrl);
    if (lenses.some(l => l.key === p.lens)) { setLens(p.lens); setPower(1); }
  }, [fromLens]);
  // UX gap 17 (publishFinalCheck, OFF): one last look, then the same publish() below; the sheet waits until it is saved.
  const finalOn = useSwitch('publishFinalCheck'); const [checkOpen, setCheckOpen] = useState(false); const meNow = useSession(x => x.accounts.find(a => a.id === x.activeId));
  const checkFacts = (): CheckFacts => {
    const story = mode === 'story', cur = tray.current();
    const who = audience === 'public' ? (story ? $t('app.screens.Studio.fc_everyone', 'Everyone') : $t('app.screens.Studio.fc_public', 'Everyone, on Glow and the LoopVib website'))
      : audience === 'circle' ? $t('app.screens.Studio.fc_circle', 'Your circle') : audience === 'quiet' ? $t('app.screens.Studio.fc_quiet', 'Quiet share: in the app only')
      : audience === 'members' ? $t('app.screens.Studio.fc_members', 'Your members') : $t('app.screens.Studio.fc_chosen', 'Only the people you chose');
    const also = [trial && tryOk ? $t('app.screens.Studio.fc_trial', 'People who don\'t follow you yet, first') : '', fromHush && audience === 'public' ? $t('app.screens.Studio.fc_hush_copy', 'A public copy of your Hush photo or video') : '',
      toChat && isOnline && audience !== 'chosen' && !(trial && tryOk) && !story ? $t('app.screens.Studio.fc_chat', 'A chat you pick next') : ''].filter(Boolean);
    return { asName: meNow?.name || meNow?.handle || '', asHandle: meNow?.handle ?? null, asHue: meNow?.hue ?? 260, who, also, story, scheduled: !story && schedAt != null,
      when: story ? $t('app.screens.Studio.fc_story_when', 'Now, for {h} hours').replace('{h}', String(hoursOk)) : schedAt != null ? fmt(schedAt) : $t('app.screens.Studio.fc_now', 'Now'),
      warns: publishWarnings({ mode, text, media: cur.length || (fromHush?.url ? 1 : 0), link: webLink, linkOn: linksOn, schedAt: story ? null : schedAt, now: Date.now() }) };
  };
  const postChecked = async () => { webAck = true; try { await publish(); } finally { setCheckOpen(false); } };
  const openPreview = () => { const cur = tray.current(); navigation.navigate('PublishPreview', { mode, text, photos: cur.filter(x => x.file.kind === 'image').length, videos: cur.filter(x => x.file.kind === 'video').length }); };
  const publishChecked = async () => {
    const words = await guardWords(text, { open: audience === 'public', post: true }); if (words === null) return; if (words !== text) { setText(words); return show($t('app.screens.Studio.hidden_look', 'Hidden. Look at your words once more, then post.')); }      // privateGuard (OFF)
    if (audience !== 'public' || mode === 'story' || ((webAck || simple) && !fromHush)) return publish();      // simple: the line under Everyone says it; a copy of a private Hush file still asks
    const msg = fromHush ? 'A public copy of your Hush photo/video will appear in Glow and on the LoopVib website. The chat stays private.' : 'Public posts appear in Glow and on the LoopVib website. Use Circle or Quiet share to keep it in the app.';
    const ok = () => { webAck = true; publish(); };
    confirm({ title: 'Post to Glow + website?', message: msg, ok: 'Post' }).then(yes => { if (yes) ok(); });
  };
  const publish = async () => {
    const wait = chosenStop(audience, chosen, chosenOk); if (wait) return show(wait, 'err');      // never sent to more people instead
    if (mode === 'story' && heldChoice) return show(`${BLINK_NOT_YET} ${$t('app.screens.Studio.choose_who_sees_again', 'Choose who sees it again.')}`, 'err');
    if (mode === 'story' && aiText && text.trim()) return show($t("app.screens.Studio.ai_not_blink", "A Blink can't carry the \"Made with AI\" label yet. Clear this text and write your own, or share it as a post."), 'err');
    if (captionMissing(text, !!local || tray.items.length > 0 || !!fromHush?.url)) return show(mode === 'story' ? 'Add a line of text, a photo or a video to your story' : 'Write something or add a photo or video', 'err');
    if (rulesOn) { const cur = tray.current(); const why = publishProblem(mode, { photos: cur.filter(x => x.file.kind === 'image').length, videos: cur.filter(x => x.file.kind === 'video').length }, maxPhotos); if (why) return show(why, 'err'); }
    if (local?.kind === 'video' && tooLong(local.duration, vEdit.trimEnd - vEdit.trimStart, vidMax)) { setOpen('edit'); setTool('video'); return show($t('app.screens.Studio.video_too_long', 'Videos can be up to {max} — use Auto Cut or trim').replace('{max}', fmtDur(vidMax)), 'err'); }
    const stop = tray.current().some(x => x.file.kind === 'video') ? voiceStop(vEdit, { mode, items: tray.current().length, collab }) : null; if (stop) return show(stopText(stop), 'err');   // never sent with the real voice instead
    if (tagMemOn) { const next = withTags(myTags, text); setMyTags(next); saveTags(tagAccount, next); }   // L1633: remembered for next time
    const held = schedAt == null ? await nightHold(text, isOnline && schedOn && mode !== 'story') : 0; if (held === null) return; const goAt = held || schedAt;      // a hot post at night (OFF)
    const multi = mode === 'post' && extra.length > 0; const sched = mode !== 'story' && goAt != null;
    if (!isOnline && (multi || sched)) return show($t('app.screens.Studio.go_online_to_post', 'Go online to post several photos or schedule a post'), 'err');
    if (sched && goAt! < Date.now() + 60_000) return show($t('app.screens.Studio.publish_time_min', 'Pick a publish time at least a minute from now'), 'err');
    if (tray.isLocked()) return;  // already publishing (a second tap)
    const release = tray.hold();
    const isStory = mode === 'story';
    // The outbox carries one file and one request. Anything more (several items, a schedule, Darkroom edits, layers, removed parts, product tags) can't be replayed faithfully.
    const lossy = () => tray.items.length > 1 || sched || (altOn && !isStory && anyAlt(tray.current(), alts)) || (darkroomOn && !!tray.apiEdits()) || (!isStory && (afterPost() || (cutsOn && cuts.length > 0)));
    const toOutbox = () => {
      const id = isStory ? frameId(first?.id ?? 'main') : uid('p');
      const poll = pollQ.trim() && pollO.split(',').filter(x => x.trim()).length >= 2 ? { q: pollQ.trim(), options: pollO.split(',').map(x => x.trim()).filter(Boolean).slice(0, 4), ...quizBody(pollO.split(',').map(x => x.trim()).filter(Boolean).slice(0, 4), quizRight, quizWhy) } : undefined;
      const body: any = isStory ? { id, text: text.trim(), hue, lens: lens === 'none' ? null : lens, ...(local ? recipeOf(lens, power, looks) : {}), ...blinkLayers, place: place || null, hours: hoursOk, ...limBody(limOn ? lim : null, limCan), ...blinkAudience(audience, chosen), ...(chainOf ? { chainOf } : chainOpen ? { chainOpen: true } : {}) }
        : { id, poll, kind: 'photo', text: text.trim(), hue, mood, interest: 'Life', place: place || undefined, lens: lens === 'none' ? undefined : lens, ...(local && mode !== 'thought' ? recipeOf(lens, power, looks) : {}), lat: coords?.lat, lng: coords?.lng, tags, collab: collab.trim() || undefined, sound: soundPick?.id, ...membersBody(audience, minTier, myTiers), ...chosenBody(audience, chosen), mediaKind: local?.kind, edit: local?.kind === 'video' ? withCover(vEdit) : undefined, ...(aiText && text.trim() ? { aiMade: true } : {}),
          ...(linksOn && webLink.trim() ? { link: webLink.trim() } : {}), ...(trial && tryOk ? { audience: 'trial' } : {}), ...(local?.kind === 'video' && videoType ? { videoType } : {}), ...(hooksOn && hook && local?.kind === 'video' ? { hook: { id: hook.id, topic: hook.topic } } : {}) };      // a trial stays a trial, also when it goes out later
      enqueue({ id, kind: isStory ? 'spark' : 'post', path: isStory ? '/sparks' : '/posts', body, file: fileOf(), fileField: 'mediaUrl', label: `${isStory ? 'Story' : 'Post'} · ${text.trim().slice(0, 30)}` });
      if (body.sound && useSoundPick.getState().pick?.id === body.sound) useSoundPick.getState().set(null);
      sent();
    };
    const fileOf = () => (local ? { uri: local.uri, name: local.kind === 'video' ? (local.mime?.includes('quicktime') ? 'clip.mov' : local.mime?.includes('webm') ? 'clip.webm' : 'clip.mp4') : (local.mime?.includes('png') ? 'photo.png' : 'photo.jpg'), mime: local.mime ?? (local.kind === 'video' ? 'video/mp4' : 'image/jpeg'), size: 0 } : undefined);
    // The page closes at once and the photo or video goes on in the outbox: Home shows how far it is.
    if (sendsInBack({ on: backOn, online: isOnline, file: !!local && !first?.url, lossy: lossy(), toChat, first: !isStory && firstRef.current, voice: !!vEdit.voice })) {
      try {
        if (!(await okToUploadNow(await fileSize(local!.uri).catch(() => 0), 'glow').catch(() => true))) return release();
        autoSaveOwn(local?.uri); toOutbox(); return navigation.navigate('Main', { screen: tabAlias('Home') });      // held until the page is gone: a second tap is not a second post
      } catch (e: any) { release(); return show(e?.message ?? $t('app.screens.Studio.not_sent', 'Not sent. Try again.'), 'err'); }
    }
    setBusy(true);
    try {
      let mediaUrl: string | null = null;
      let urls: string[] = [];
      try { if (local && isOnline) { urls = await tray.uploadAll(); mediaUrl = urls[0] ?? null; } }
      catch (e: any) { if (!/Failed to fetch|Network|offline/i.test(e.message ?? '')) throw e; mediaUrl = null; (e as any).offline = true; throw Object.assign(new Error('offline'), { offline: true }); }
      if (mode === 'story') {
        // several items → one Blink each, in tray order (the first carries the chain settings)
        // Each frame keeps a stable id per tray item, so a retry after a partial failure re-sends the same ids (the server
        // returns the existing Blink) instead of duplicating frames. A connection drop queues the remaining frames.
        let lost = false;
        const queueSpark = (b: any, file?: any) => enqueue({ id: b.id, kind: 'spark', path: '/sparks', body: b, file, fileField: file ? 'mediaUrl' : undefined, label: `Story · ${b.text.slice(0, 30)}` });
        if (isOnline && urls.length > 1) {
          for (let i = 1; i < urls.length; i++) {
            const fb = { id: frameId(tray.items[i]?.id ?? `i${i}`), text: text.trim(), hue, lens: lens === 'none' ? null : lens, ...(local ? recipeOf(lens, power, looks) : {}), ...blinkLayers, mediaUrl: urls[i], place: place || null, hours: hoursOk, ...limBody(limOn ? lim : null, limCan), ...blinkAudience(audience, chosen), ...(chainOf ? { chainOf } : {}) };
            if (lost) { queueSpark(fb); continue; }
            try { const sp = await call<any>('POST', '/sparks', fb); useSocial.setState(s => ({ sparks: [sp, ...s.sparks.filter(x => x.id !== sp.id)] })); }
            catch (e: any) { if (!isNetworkError(e)) throw e; lost = true; queueSpark(fb); }
          }
        }
        const spBody: any = { id: frameId(first?.id ?? 'main'), text: text.trim(), hue, lens: lens === 'none' ? null : lens, ...(local ? recipeOf(lens, power, looks) : {}), ...blinkLayers, mediaUrl, place: place || null, hours: hoursOk, ...limBody(limOn ? lim : null, limCan), ...blinkAudience(audience, chosen), ...(chainOf ? { chainOf } : chainOpen ? { chainOpen: true } : {}) };
        if (isOnline && lost) { queueSpark(spBody); sent(); show($t('app.screens.Studio.saved_offline_stories', 'Saved offline — the rest of your stories go live when you reconnect')); setTimeout(() => navigation.goBack(), 900); return; }
        if (isOnline) { try { const sp = await call<any>('POST', '/sparks', spBody); useSocial.setState(s => ({ sparks: [sp, ...s.sparks.filter(x => x.id !== sp.id)] })); } catch (e: any) { if (!isNetworkError(e)) throw e; queueSpark(spBody, spBody.mediaUrl ? undefined : fileOf()); replaced(); show($t('app.screens.Studio.saved_offline_story', 'Saved offline — your story goes live when you reconnect')); setTimeout(() => navigation.goBack(), 900); return; } }
        else useSocial.setState(s => ({ sparks: [{ id: uid('s'), by: 'me', hue, text: text.trim(), at: Date.now(), lens, ...recipeOf(lens, power, looks), ...blinkLayers, mediaUrl: local?.uri ?? null, place, close: audience !== 'public', expiresAt: Date.now() + hoursOk * 3600_000 }, ...s.sparks] }));
        sent(); show(chainOf ? 'Your frame joined the chain' : `Story live for ${hoursOk}h`); setTimeout(() => navigation.goBack(), 700); return;
      }
      const body: any = { ...(linksOn && webLink.trim() ? { link: webLink.trim() } : {}), id: uid('p'), kind: mode === 'thought' ? 'thought' : 'photo', ...(mode === 'thought' && tAspect ? { aspect: tAspect } : {}), text: text.trim(), hue, mood, interest: 'Life', place: place || undefined, bg: mode === 'thought' ? bg : undefined,
        mediaUrl: mediaUrl ?? undefined, lens: lens === 'none' ? undefined : lens, ...(local && mode !== 'thought' ? recipeOf(lens, power, looks) : {}), lat: coords?.lat, lng: coords?.lng, tags, collab: collab.trim() || undefined, sound: soundPick?.id, ...membersBody(audience, minTier, myTiers), ...chosenBody(audience, chosen), mediaKind: local?.kind, edit: local?.kind === 'video' ? withCover(vEdit) : undefined, poll: pollQ.trim() && pollO.split(',').filter(x => x.trim()).length >= 2 ? { q: pollQ.trim(), options: pollO.split(',').map(x => x.trim()).filter(Boolean).slice(0, 4), ...quizBody(pollO.split(',').map(x => x.trim()).filter(Boolean).slice(0, 4), quizRight, quizWhy) } : undefined };
      if (trial && tryOk) body.audience = 'trial';      // shown to people who don't follow them first
      if (local?.kind === 'video' && videoType) body.videoType = videoType;
      if (hooksOn && hook && local?.kind === 'video' && mode === 'post') body.hook = { id: hook.id, topic: hook.topic };   // L1101: kept as canvas.hook
      const described = altOn && mode === 'post' && anyAlt(tray.current(), alts);
      if ((multi && urls.length > 1) || (described && urls.length)) body.media = described ? newMedia(urls, tray.current(), alts) : urls.map(url => ({ url }));
      if (sched) body.publishAt = goAt;
      if (aiText && text.trim()) body.aiMade = true;
      const same = `post:${useSession.getState().activeId}:${JSON.stringify({ ...body, id: 0 })}`; if (isOnline) body.id = retryId(same);   // Post pressed again after a lost answer or a later step that failed: the same post, not a second one
      if (sched && isOnline) { await applyDual(await applyEdits(await call<any>('POST', '/posts', body))); arrived(same); sent(); show($t('app.screens.Studio.scheduled_for', 'Scheduled for {when}').replace('{when}', fmt(goAt!))); setTimeout(() => navigation.replace('Scheduled'), 700); return; }
      if (isOnline) { try { let p = await call<any>('POST', '/posts', body); p = await applyCanvas(p); p = await applyEdits(p); p = await applyDual(p); p = await applyShopTags(p); if (cutsOn && cuts.length && local?.kind === 'video') { try { await applyCuts(call as any, p.id, (vEdit.trimEnd || local.duration || 0) - vEdit.trimStart, cuts, vEdit.speed || 1); } catch (e: any) { show($t("app.screens.Studio.cuts_later", "Posted. The removed parts couldn't be applied; open the timeline to try again."), 'err'); } } arrived(same); autoSaveOwn(local?.uri); if (waitsForVoice(p)) { if (body.sound) useSoundPick.getState().set(null); sent(); show($t("app.screens.Studio.voice_waits", "Your Drop goes out when its voice effect is ready")); setTimeout(() => navigation.replace('Scheduled'), 900); return; } useSocial.setState(s => ({ posts: [p, ...s.posts.filter(x => x.id !== p.id)] })); if (body.sound) useSoundPick.getState().set(null); } catch (e: any) { if (!isNetworkError(e) || afterPost()) throw e; arrived(same); enqueue({ id: body.id, kind: 'post', path: '/posts', body, file: fileOf(), fileField: local ? 'mediaUrl' : undefined, label: `Post · ${body.text.slice(0, 30)}` }); replaced(); show($t('app.screens.Studio.saved_offline_post', 'Saved offline — your post posts when you reconnect')); setTimeout(() => navigation.goBack(), 900); return; } }
      else useSocial.setState(s => ({ posts: [{ ...body, mediaUrl: local?.uri ?? null, by: 'me', at: Date.now(), reactions: { heart: 0, fire: 0, laugh: 0, touch: 0, clap: 0, boom: 0 }, comments: [], shares: 0, views: 0, mine: true }, ...s.posts] }));
      const firstDrop = firstRef.current; sent(); show(firstDrop ? 'Your first post is live' : audience === 'quiet' ? 'Saved as a Quiet Share' : 'Posted'); if (firstDrop) setParty(true);
      setTimeout(() => (toChat && isOnline && audience !== 'chosen' && body.audience !== 'trial' ? navigation.replace('ShareToChat', { type: 'post', id: body.id, title: body.text }) : navigation.navigate('Main', { screen: tabAlias('Home') })), firstDrop ? 1500 : 700);
    } catch (e: any) {
      if (e?.offline) {   // couldn't upload the photo/video: queue the whole Drop/Blink with its file
        if (lossy()) { show($t('app.screens.Studio.offline_upload_failed', "You're offline — couldn't upload your media. Your post is kept here; try again when you reconnect"), 'err'); return; }
        toOutbox(); show($t('app.screens.Studio.saved_offline_uploads', 'Saved offline — uploads automatically when you reconnect')); setTimeout(() => navigation.goBack(), 900);
      } else show(e.message, 'err');
    } finally { release(); setBusy(false); setProg(null); }
  };

  const wrapFoot = (btns: React.ReactNode) => swipeOn ? <View style={{ flex: 1, gap: S.sm }}>
    <Segmented options={MODES.map(m => ({ key: m, label: m === 'post' ? lxDrop : m === 'story' ? lxBlink : lxThought }))} value={mode as any} onChange={k => setMode(k as any)} />
    <View style={{ flexDirection: 'row', gap: S.sm }}>{btns}</View></View> : btns;
  // Simple: the words come right under the photo, where they are seen without scrolling.
  const captionUp = simple && !!local && mode !== 'thought' && !quick; const captionBox = <View style={{ marginTop: S.lg }}><Field label={mode === 'story' ? 'Story text' : 'Caption — use #tags and @mentions'} value={toBox(text)} onChangeText={b => { const v = fromBox(b); setText(v); if (!v.trim()) setAiText(false); }} onSelectionChange={mf.onSelectionChange} onFocus={() => mf.setOpen(false)} multiline placeholder={mode === 'story' ? 'Say it in a line' : 'Say something real… #chai @name'} maxLength={capMax} /><View style={{ alignItems: 'flex-end' }}><MojiKeyButton f={mf} /></View><SuggestBar text={text} kind="vibe" f={mf} /><MojiKeyboard f={mf} /><TalkCardButton onText={t => setText(x => (x ? x + ' ' : '') + t)} onStyle={b => { setMode('thought'); setBg(b); }} /><KeywordHelp text={text} place={place || undefined} onUse={v => setText(v.slice(0, capMax))} /></View>;   // next phase #10: speak the caption (existing Talk Card, its own switches)
  const goShare = shutAge ? () => show(ageWords(shutAge), 'err') : finalOn ? () => setCheckOpen(true) : publishChecked;
  const after = <>{finalOn ? <PublishCheck open={checkOpen} facts={checkFacts()} busy={busy} progress={prog} onPost={() => { void postChecked(); }} onClose={() => setCheckOpen(false)} /> : null}
      <Celebrate show={party} onDone={() => setParty(false)} />
      {toast}</>;
  // Camera first (owner 27 Dec 2026, features.snapFirst, OFF): the camera, then the picture, each over the whole screen. The page below is "All settings" and stays what it was.
  const view = snapView({ on: snap, closed: !!shutAge, mode, media: tray.items.length, words: snapWords, all: snapAll, handed: handedIn(route?.params), ready: asked && draftLoad === 'idle', text: !!text.trim() });
  if (view === 'camera') return <FooterHost><SnapCamera navigation={navigation} live={liveOn} noLenses={!!chainOf} mode={mode === 'story' ? 'story' : snapClip ? 'clip' : 'post'} look={lens} onLook={(k, a) => { setLens(k); setPower(a ?? 1); }} show={show} onClose={() => (navigation.canGoBack() ? navigation.goBack() : navigation.navigate('Main', { screen: tabAlias('Home') }))}
    onMode={(m: SnapMode) => { if (m === 'live') return navigation.navigate('Live'); if (m === 'words') { if (mode === 'story') setSnapWords(true); else setMode('thought'); return; } if (m === 'story' || m === 'post') lastShot.current = m; setSnapClip(m === 'clip'); setMode(m === 'story' ? 'story' : 'post'); }}
    onTaken={f => tray.add([f])} onGallery={() => { void fromGallery(snapClip ? 'videos' : 'all'); }} offer={offer ? { go: takeOffer, drop: () => { setOffer(null); clearLocal(COMPOSE); } } : null} />{after}</FooterHost>;
  if (view === 'picture') { const vid = local?.kind === 'video', cityNow = place.split(',').pop()?.trim(), edited = !!first && !isNoEdit(first.edit); const all = (k: string | null, o: 'edit' | 'more' | null = null) => () => { setSnapLooks(false); setSnapAll(true); setOpen(o); setTool(k); };
    const over = <>{textOk ? <CanvasText stickers={layers} /> : null}{drawOk ? <CanvasDrawing drawing={toServer(drawing)} /> : null}</>;
    const said = mode === 'story' && text ? <Text style={s.storyText}>{text}</Text> : null; const base = (w: number, h: number, k: string) => <Media uri={local?.uri} hue={hue} lens={k} city={cityNow} h={h} />;
    const stage = (w: number, h: number) => vid ? <View style={{ width: w, height: h, overflow: 'hidden' }}><VideoClip uri={local!.uri} edit={vEdit} lens={drawn} city={cityNow} muted={!hear || busy} h={h} />{said}{over}</View>
      : local && edited ? <EditedMedia uri={local.uri} edit={toApiEdit(first!.edit, first!.file.width, first!.file.height)}>{over}</EditedMedia>
      : local ? <SwipeLooks value={lens} onPick={(k, a) => { setLens(k); setPower(a ?? 1); }} peek={k => base(w, h, k)}><Media uri={local.uri} hue={hue} lens={drawn} city={cityNow} h={h}>{said}{over}</Media></SwipeLooks>
      : <Pressable accessibilityRole="button" accessibilityLabel={$t("app.screens.Studio.change_cover_colour", "Change cover colour")} onPress={() => setHue((hue + 47) % 360)}><Media hue={hue} lens="none" h={h}><Text style={[s.storyText, { color: coverInk.ink, textShadowColor: 'transparent' }]}>{text || $t("app.screens.Studio.snap_words", "Write something. Tap for another colour.")}</Text></Media></Pressable>;
    const tools: SnapTool[] = ([['looks', 'palette', $t("app.screens.Studio.quick_filters", "Filters"), () => { setSnapSug(false); setSnapLooks(x => !x); }, !!local && !edited, snapLooks], ['sug', 'spark', $t('app.screens.Studio.reel_suggest', 'Suggest hashtags and captions'), () => { setSnapLooks(false); if (!snapSug) askSug(); setSnapSug(x => !x); }, sugOn && isOnline, snapSug], ['layers', 'text', $t("app.screens.Studio.tool_layers", "Text and stickers"), all('layers'), !!local && textOk], ['draw', 'wand', $t("app.screens.Studio.tool_draw", "Draw"), all('draw'), !!local && drawOk],
      ['hear', 'wave', $t("app.screens.Studio.hear_it", "Play the sound here"), () => setHear(x => !x), vid, hear], ['video', 'scissors', $t("app.screens.Studio.quick_trim", "Trim and speed"), all('video', 'edit'), vid], ['add', 'plus', $t("app.screens.Studio.snap_add", "Add another photo or video"), () => { void fromGallery('all'); }, !!local && tray.items.length < (mode === 'story' ? 10 : maxPhotos)], ['all', 'gear', $t("app.screens.Studio.snap_all", "All settings"), all(null), true]] as [string, any, string, () => void, boolean, boolean?][]).filter(x => x[4]).map(([key, icon, label, go, , on]) => ({ key, icon, label, go, on }));
    const drop = () => { for (const x of [...tray.current()]) tray.remove(x.id); setSnapWords(false); setSnapLooks(false); setText(''); setLayers([]); setDrawing([]); clearLocal(COMPOSE); };
    return <FooterHost><SnapReview key={first?.id ?? 'words'} pic={local ? { w: first?.file.width, h: first?.file.height } : undefined} stage={stage} tools={tools} text={text} onText={v => { const n = v.slice(0, capMax); setText(n); if (!n.trim()) setAiText(false); }} max={capMax} hint={mode === 'story' ? $t("app.screens.Studio.snap_say", "Add words") : $t("app.screens.Studio.snap_caption", "Add a caption, #tags or @names")}
      who={[{ key: 'public', label: $t("app.screens.Studio.everyone", "Everyone"), icon: 'globe' }, { key: 'circle', label: $t("app.screens.Studio.close_friends", "Close friends"), icon: 'heart' }, ...(mode !== 'story' ? [{ key: 'quiet', label: $t("app.screens.Studio.only_me", "Only me"), icon: 'lock' as const }] : [])]} whoAt={audience} onWho={k => choose(k as typeof audience)}
      whoElse={heldChoice ? $t("app.screens.Studio.who_sees_it", "WHO SEES IT") : audience === 'chosen' ? $t("app.screens.Studio.chosen", "Chosen people") : audience === 'members' ? $t("app.r105.members", "Members") : null} busy={busy} progress={prog} share={schedAt ? $t("app.screens.Studio.schedule", "Schedule") : $t("app.screens.Studio.share", "Share")} onShare={goShare} onDrop={drop} onMore={all(null)}
      more={tray.items.length > 1 ? $t("app.screens.Studio.snap_many", "{n} photos and videos").replace('{n}', String(tray.items.length)) : null} note={<ActingAsChip navigation={navigation} compact />}
      panel={snapSug ? <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: S.xs, paddingHorizontal: S.md }}>{!sug ? <Text style={{ color: '#fff' }}>{$t("app.screens.Studio.snap_wait", "One moment")}</Text> : !sug.hashtags.length && !sug.captions.length ? <Text style={{ color: '#fff' }}>{$t("app.screens.Studio.snap_nothing", "Write a word or two first, then ask again.")}</Text> : <>{sug.captions.map(c => <Chip key={'c' + c} label={c} onPress={() => setText((c + ' ' + text).slice(0, capMax))} />)}{sug.hashtags.map(t => <Chip key={'s' + t} label={t} onPress={() => setText(addTag(text, t, capMax))} />)}</>}</View> : snapLooks && local && !edited ? <LookPicker dark uri={vid ? null : local.uri} hue={hue} kind={vid ? 'video' : 'photo'} value={lens} onPick={(k, a) => { setLens(k); setPower(a ?? 1); }} art={first?.file.kind === 'image' ? { uri: first.file.uri, w: first.file.width, h: first.file.height, onMade: f => putArt(tray, first.id, f, m => show(m, 'err')) } : null} strength={power} onStrength={looks ? setPower : undefined} /> : null} />{after}</FooterHost>; }
  return (
    <FooterHost>
      <Screen bottom={280} noTop>
        <Ev motionKey="glow.draft_saved" kind="shimmer" when={savedOnce.current} trigger={savedOnce.current}><Header title={simple ? (mode === 'story' ? $t("app.screens.Studio.new_story", "New story") : $t("app.screens.Studio.new_post", "New post")) : $t("app.screens.Studio.make", "Make")} sub={simple ? (draft.state === 'saved' ? $t("app.screens.Studio.draft_saved", "Draft saved") : undefined) : draft.state === 'saving' ? 'Saving draft…' : draft.state === 'saved' ? 'Draft saved · syncs to your other devices' : narrow ? undefined : 'Post, thought or story'} right={<View style={{ flexDirection: 'row', gap: S.xs, alignItems: 'center' }}>{swipeOn && !simple ? <Btn small iconOnly kind="ghost" title={$t("app.screens.Studio.studio_memes_sounds_more", "Studio · memes, sounds & more")} icon="palette" onPress={() => navigation.navigate('StudioHub')} /> : null}{!simple || touch || tool ? <><Btn small iconOnly={narrow} kind="ghost" title={$t("app.screens.Studio.undo", "Undo")} icon="undo" disabled={!canUndo(lh) && !lh.live} onPress={undo} /><Btn small iconOnly={narrow} kind="ghost" title={$t("app.screens.Studio.redo", "Redo")} icon="redo" disabled={!canRedo(lh)} onPress={() => { setTEdit(false); setLh(h => lRedo(tidy(h))); }} /></> : null}{draftsOn && isOnline && !swipeOn && !simple ? <Btn small iconOnly={narrow} kind="ghost" title={$t("app.screens.Studio.save_draft", "Save draft")} icon="check" disabled={draft.state === 'saving'} onPress={() => void draft.saveNow()} /> : null}{draftsOn && isOnline ? <Btn small iconOnly={narrow} kind="ghost" title={$t("app.screens.Studio.drafts", "Drafts")} icon="archive" onPress={() => navigation.navigate('Drafts')} /> : null}</View>} /></Ev>
        <ActingAsChip navigation={navigation} compact />{/* UX gap 9: which account this goes out from (actingAsChip, OFF) */}
        {snap && snapAll && (tray.items.length || mode === 'story') ? <Btn small kind="ghost" icon="back" title={$t("app.screens.Studio.snap_back", "Back to the picture")} onPress={() => { setSnapAll(false); setTool(null); setOpen(null); }} style={{ alignSelf: 'flex-start', marginBottom: S.sm }} /> : null}
        {simple && mode !== 'story' && !tray.items.length ? <Btn small kind="ghost" icon={mode === 'thought' ? 'image' : 'text'} title={mode === 'thought' ? $t("app.screens.Studio.with_photo", "Add a photo or video") : $t("app.screens.Studio.words_only", "Write words only")} onPress={() => { if (mode === 'post') return setMode('thought'); setMode('post'); if (!snap) void fromGallery('all'); }} style={{ alignSelf: 'flex-start', marginBottom: S.sm }} /> : null}
        {mode !== 'thought' ? <RecentShots max={mode === 'story' ? 10 : maxPhotos} onAdd={f => tray.add(f)} /> : null}
        {(oneTap || (simple && !tray.items.length)) && mode !== 'thought' ? <View style={{ flexDirection: 'row', gap: S.sm, marginBottom: S.sm }}>{/* R171: one tap to the camera or the gallery (features.makeOneTap, OFF) */}
          <Btn title={$t("app.screens.Studio.camera", "Camera")} icon="camera" style={{ flex: 1 }} onPress={() => camOn ? navigation.navigate('MakeCamera') : pickMany('camera', { allow: 'all' }).then(f => { if (f.length) tray.add(f); }).catch((e: any) => show(e.message, 'err'))} />
          <Btn title={$t("app.screens.Studio.gallery", "Gallery")} icon="image" kind="ghost" style={{ flex: 1 }} onPress={() => pickMany('gallery', { allow: 'all', max: mode === 'story' ? 10 : maxPhotos }).then(f => { if (f.length) tray.add(f); }).catch((e: any) => show(e.message, 'err'))} />
        </View> : null}
        {swipeOn || simple ? null : <><Chip label={$t("app.screens.Studio.studio_memes_sounds_more", "Studio · memes, sounds & more")} icon="palette" onPress={() => navigation.navigate('StudioHub')} />
        <View style={{ height: 8 }} /></>}
        {mode === 'story' && cardsOn ? <Btn small kind="ghost" icon="layers" title={$t("app.screens.Studio.post_card", "Post card")} onPress={() => navigation.navigate('StoryMaker', { card: {} })} style={{ alignSelf: 'flex-start', marginBottom: S.sm }} /> : null}
        {shutAge ? <AgeClosed age={shutAge} show={show} /> : null}
        {offer ? <Card style={{ marginBottom: S.sm }}>
          <Text style={T.body}>{$t("app.r187.continue_draft", "Continue where you left off?")}</Text>
          <Text style={T.small}>{$t("app.r187.continue_draft_sub", "Your last unposted Drop or Blink was kept on this phone.")}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
            <Btn small title={$t("app.r187.continue", "Continue")} onPress={takeOffer} />
            <Btn small kind="ghost" title={$t("app.r187.start_fresh", "Start fresh")} onPress={() => { setOffer(null); clearLocal(COMPOSE); }} />
          </View>
        </Card> : null}
        {draftLoad === 'failed' ? <Card style={{ marginBottom: S.sm }}><Text style={T.small}>{$t("app.screens.Studio.couldn_t_open_your_draft_autosave_is_pau", "Couldn't open your draft. Autosave is paused so it isn't overwritten.")}</Text><Btn small kind="ghost" icon="redo" title={$t("app.screens.Studio.try_again", "Try again")} onPress={loadDraft} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} /></Card> : null}
        {swipeOn || simple ? null : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
          <Chip label={$t("app.screens.Studio.drop", "Drop")} icon="image" active={mode === 'post'} onPress={() => setMode('post')} />
          <Chip label={$t("app.screens.Studio.thought", "Thought")} icon="text" active={mode === 'thought'} onPress={() => setMode('thought')} />
          <Chip label={$t("app.screens.Studio.blink", "Blink")} icon="clock" active={mode === 'story'} onPress={() => setMode('story')} />
        </View>}

        <View style={swipeOn ? { marginTop: S.sm, marginHorizontal: -(S.lg + 4) } : { marginTop: S.lg, ...(touch ? { zIndex: 2 } : null) }} {...(swipeOn && !simple && !touch ? swipe.panHandlers : {})}>
          {mode === 'thought' ? (
            <View><Mo motionKey="glow.r72_create_make_aspect_ratio_morph" trigger={tAspect}><View style={[s.thought, { backgroundColor: bg, overflow: 'hidden' }, tAspect ? { aspectRatio: ({ '16:9': 16 / 9, '9:16': 9 / 16, '1:1': 1, '4:5': 4 / 5 } as any)[tAspect], minHeight: 0 } : null]}>{skyGrad && bg === BGS[0] ? <LinearGradient colors={[skyGrad.c.accent, skyGrad.c.accent2]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={StyleSheet.absoluteFill} /> : null}<Text style={s.thoughtT}>{text || 'Your thought appears here…'}</Text></View></Mo>
              <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginTop: S.sm, paddingHorizontal: swipeOn ? S.lg + 4 : 0 }}>{([null, '1:1', '4:5', '16:9', '9:16'] as const).map(a => <Chip key={a ?? 'auto'} label={a ?? 'Auto'} active={tAspect === a} onPress={() => setTAspect(a)} />)}</View></View>
          ) : (
            touch && local ? <View style={{ alignSelf: 'center', width: tf.w, height: tf.h }}><View style={{ width: tf.w, height: tf.h, borderRadius: 26, overflow: 'hidden' }}>
              {local.kind === 'video' ? <VideoClip uri={local.uri} edit={vEdit} lens={drawn} city={place.split(',').pop()?.trim()} muted={!hear || busy} h={tf.h} /> : apiEdit ? <EditedMedia uri={local.uri} edit={apiEdit} width={tf.w} height={tf.h} /> : <Media uri={local.uri} hue={hue} lens={drawn} city={place.split(',').pop()?.trim()} h={tf.h} />}
              {drawOk ? <CanvasDrawing drawing={toServer(drawing)} /> : null}{touchOn}</View><BinSpot over={bin} w={tf.w} h={tf.h} /></View> :
            local?.kind === 'video' ? <View style={{ borderRadius: 26, overflow: 'hidden' }}><VideoClip uri={local.uri} edit={vEdit} lens={drawn} city={place.split(',').pop()?.trim()} muted={!hear || busy} h={mode === 'story' ? 420 : 380} />{textOk ? <CanvasText stickers={layers} /> : null}{drawOk ? <CanvasDrawing drawing={toServer(drawing)} /> : null}</View> :
            local && first && !isNoEdit(first.edit) ? <EditedMedia uri={local.uri} edit={toApiEdit(first.edit, first.file.width, first.file.height)} radius={26}>{textOk ? <CanvasText stickers={layers} /> : null}{drawOk ? <CanvasDrawing drawing={toServer(drawing)} /> : null}</EditedMedia> :
            !local ? <View style={s.coverRow}>
              <Pressable accessibilityRole="button" onPress={() => setHue((hue + 47) % 360)} style={{ width: COVER_TILE.w }} accessibilityLabel={$t("app.screens.Studio.change_cover_colour", "Change cover colour")}>
                <Media hue={hue} lens="none" h={COVER_TILE.h} radius={COVER_TILE.radius}>{mode === 'story' && text ? <View style={[StyleSheet.absoluteFill, { justifyContent: 'center', padding: S.sm }]}><Text style={[s.coverTileText, { color: coverInk.ink }]} numberOfLines={3}>{text}</Text></View> : null}</Media>
              </Pressable>
              <View style={{ flex: 1, gap: S.xs }}><Text style={[T.body, { color: C.ink, fontWeight: '700' }]}>{$t("app.screens.Studio.colour_cover", "Colour cover")}</Text><Text style={[T.small, { color: C.inkSoft }]}>{$t("app.screens.Studio.cover_tile_hint", "Tap the tile for another colour. It follows your light, dark or glass look.")}</Text></View>
            </View> :
            <SwipeLooks value={lens} onPick={(k, a) => { setLens(k); setPower(a ?? 1); }} peek={k => <Media uri={local?.uri} hue={hue} lens={k} city={place.split(',').pop()?.trim()} h={mode === 'story' ? 420 : 330} radius={26} />}>
            <Media uri={local?.uri} hue={hue} lens={drawn} city={place.split(',').pop()?.trim()} h={mode === 'story' ? 420 : 330} radius={26}>
              {mode === 'story' && text ? <Text style={s.storyText}>{text}</Text> : null}{textOk ? <CanvasText stickers={layers} /> : null}{drawOk ? <CanvasDrawing drawing={toServer(drawing)} /> : null}
            </Media>
            </SwipeLooks>
          )}
        </View>

        {touch ? <TouchBar list={layers} onChange={setLayers} at={tAt} setAt={setTAt} onAddText={addWords} editing={tEdit} setEditing={setTEdit} locked={held[0]} fit={fit} /> : null}
        {simple && local && mode !== 'thought' ? <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginTop: S.md }} contentContainerStyle={{ gap: S.sm, paddingRight: S.md }} accessibilityLabel={$t("app.screens.Studio.edit", "Edit")}>
          {([['sound', hear && vEdit.volume !== 0 ? 'wave' : 'mic', $t("app.screens.Studio.quick_sound", "Sound"), local.kind === 'video'], ['looks', 'palette', $t("app.screens.Studio.quick_filters", "Filters"), true], ['video', 'scissors', $t("app.screens.Studio.quick_trim", "Trim and speed"), local.kind === 'video'],
            ['layers', 'text', $t("app.screens.Studio.tool_layers", "Text and stickers"), textOk], ['draw', 'wand', $t("app.screens.Studio.tool_draw", "Draw"), drawOk]] as [string, any, string, boolean][]).filter(x => x[3]).map(([k, icon, label]) => <Chip key={k} icon={icon} label={label} active={tool === k} onPress={() => setTool(x => (x === k ? null : k))} />)}
          {quick ? <Chip icon="check" label={$t("app.screens.Studio.quick_done", "Done")} onPress={() => setTool(null)} /> : null}
        </ScrollView> : null}
        {simple && tool === 'sound' && local?.kind === 'video' ? <Card style={{ marginTop: S.md }}>
          <Row icon="wave" title={$t("app.screens.Studio.hear_it", "Play the sound here")} sub={$t("app.screens.Studio.hear_why", "Only on this page. It changes nothing in the post.")} right={<Toggle value={hear} onChange={setHear} label={$t("app.screens.Studio.hear_it", "Play the sound here")} />} />
          {volOn ? <><Text style={[T.small, { marginTop: S.sm, marginBottom: S.xs }]}>{$t("app.screens.Studio.post_volume", "How loud the post is")}</Text>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{([[0, $t("app.screens.Studio.vol_mute", "No sound")], [50, $t("app.screens.Studio.vol_half", "Half")], [100, $t("app.screens.Studio.vol_filmed", "As filmed")], [150, $t("app.screens.Studio.vol_louder", "Louder")], [200, $t("app.screens.Studio.vol_loudest", "Twice as loud")]] as [number, string][]).map(([v, label]) => <Chip key={v} label={label} active={(vEdit.volume ?? 100) === v} onPress={() => setVEdit(x => ({ ...x, volume: v }))} />)}</View>
            {(vEdit.volume ?? 100) > 100 ? <Text style={[T.small, { marginTop: S.xs }]}>{$t("app.screens.Studio.vol_louder_why", "You hear the louder sound once it is posted.")}</Text> : null}</> : null}
        </Card> : null}
        {captionUp ? captionBox : null}
        {mode !== 'thought' ? (<>
          <View style={{ marginTop: S.md, display: quick ? 'none' : 'flex' }}>
            {mode === 'post' && local?.kind === 'video' && vTypes.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginBottom: S.sm }} accessibilityLabel={$t("app.screens.Studio.video_type", "Video type")}>
              <Chip label={`Post · ${fmtDur(postVidMax)}`} active={!videoType} onPress={() => setVideoType(null)} />
              {vTypes.map(t => <Chip key={t.key} label={`${t.label} · ${fmtDur(videoMaxSec(t.key, limits, postVidMax))}`} active={videoType === t.key} onPress={() => setVideoType(t.key)} />)}
            </View> : null}
            <MediaTray magic={mode === 'story' ? 'blink' : 'post'} onSwap={(was, now) => setAlts(a => moved(a, was, now))} tray={tray} maxVideoSec={vidMax} onError={m => show(m, 'err')} editable={darkroomOn} allowedFilters={Array.isArray(glow?.lenses) ? glow!.lenses : null} />
            {dualOn && mode === 'post' && isOnline && Platform.OS !== 'web' && !tray.items.length ? <View style={{ marginTop: S.sm, flexDirection: 'row' }}><Chip icon="camera" label={$t("app.screens.Studio.front_and_back", "Front and back photo")} onPress={() => navigation.navigate('DualCamera')} /></View> : null}
            {twoPhotos ? <View style={{ marginTop: S.sm, gap: S.sm }}>
              <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{([[null, $t("app.screens.Studio.frame_two", "Two photos")], ['side', $t("app.screens.Studio.frame_side", "Side by side")], ['stack', $t("app.screens.Studio.frame_stack", "One above the other")], ['corner', $t("app.screens.Studio.frame_corner", "One in the corner")]] as const).map(([k, t]) => <Chip key={t} label={t} active={frame === k} onPress={() => setFrame(k)} />)}</View>
              {nowThenOn && frame && frame !== 'corner' ? <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: S.sm, marginTop: S.xs }}>{/* L1157 Now & Then: a word on each photo */}
                <View style={{ flex: 1 }}><Field label={$t("app.screens.Studio.then_label", "First photo, e.g. 2019")} value={ntA} onChangeText={setNtA} maxLength={24} /></View>
                <View style={{ flex: 1 }}><Field label={$t("app.screens.Studio.now_label", "Second photo, e.g. Today")} value={ntB} onChangeText={setNtB} maxLength={24} /></View>
              </View> : null}
              {frame ? <View style={{ borderRadius: 26, overflow: 'hidden' }}><DualPhoto labels={nowThenOn && frame !== 'corner' ? [ntA, ntB] : null} layout={frame} items={tray.items.map(x => ({ url: x.file.uri }))} lens={drawn} place={place} hue={hue} photos={darkroomOn ? tray.apiEdits() : null} h={330} /></View> : null}</View> : null}
            {mode === 'post' ? <AltTexts items={tray.items} locked={tray.locked} alts={alts} onChange={setAlts} /> : null}
            {mode === 'post' ? <DraftTools text={text} media={tray.items.length} alts={Object.values(alts ?? {}).map(String)} show={show} /> : null}
            <MovingChoice file={first?.file} onChange={m => first && tray.replace(first.id, { ...first.file, moving: m })} />
            <MagicFilters tray={tray} onError={m => show(m, 'err')} onSwap={(was, now) => setAlts(a => moved(a, was, now))} />
            {mode === 'story' && !heldChoice && audience !== 'chosen' && !tray.items.length ? <VoiceBlink text={text} hue={hue} hours={hoursOk} close={audience !== 'public'} onDone={() => { draft.discard(); show($t('app.screens.Studio.voice_story_live', 'Voice story live for {h}h').replace('{h}', String(hoursOk))); setTimeout(() => navigation.goBack(), 700); }} onError={m => show(m, 'err')} /> : null}
            {mode === 'story' && tray.items.length > 1 ? <Text style={[T.small, { marginTop: S.xs }]}>{tray.items.length} {$t("app.screens.Studio.items", "items →")} {tray.items.length} {$t("app.screens.Studio.blinks_posted_in_this_order", "Blinks, posted in this order")}</Text> : null}
            {busy && prog == null && tray.items.length ? <Ev motionKey="glow.upload_progress" kind="rise"><Text style={[T.small, { marginTop: S.xs }]}>{$t("app.screens.Studio.uploading", "Uploading")} {Math.round(tray.progress * 100)}%…</Text></Ev> : null}
          </View>
          {!isOnline && local ? <Text style={[T.small, { marginTop: S.xs }]}>{$t("app.screens.Studio.sign_in_to_upload_this_photo", "Sign in to upload this photo.")}</Text> : null}
          {adv('video') && local?.kind === 'video' ? (
            <Card style={{ marginTop: S.md }}>
              <Text style={T.h3}>{$t("app.screens.Studio.auto_edit", "Auto Edit")}</Text>
              {mode === 'post' ? <HookRow on={hooksOn} picked={hook?.id ?? null} onPick={pickHook} video={{ caption: text, captions: vEdit.captions, trimStart: vEdit.trimStart, coverAt: vEdit.coverAt }} /> : null}
              {timelineOn && fromHush ? <Btn small kind="ghost" title={$t("app.screens.Studio.open_the_timeline", "Open the timeline")} onPress={() => navigation.navigate('VideoTimeline', { mode: fromHush ? 'hush' : 'glow', duration: (local?.duration ?? 0) >= 1 ? local!.duration : 20, els: local?.kind === 'video' ? [{ id: 'clip', track: 'video', start: 0, end: (local.duration ?? 0) >= 1 ? local.duration : 20, label: $t("app.screens.Studio.clip", "Clip") }] : [] })} style={{ marginBottom: S.sm }} /> : null}
              <Text style={T.small}>{$t("app.screens.Studio.original_kept", "Your original clip is kept. Trims and captions can be changed later.")}</Text>
              <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, marginTop: S.sm, flexWrap: 'wrap' }}>
                <Btn small title={$t("app.screens.Studio.auto_cut_15s_hook", "Auto Cut · 15s hook")} icon="scissors" onPress={() => { const d = local.duration || 15; setVEdit(v => ({ ...v, trimStart: 0, trimEnd: Math.min(d, 15), captions: v.captions.length ? v.captions : (text.trim() ? [{ text: text.trim().slice(0, 60), align: 'center', at: 0, style: 'pop' }] : []) })); show(text.trim() ? $t('app.screens.Studio.trimmed_hook_caption', 'Trimmed to a 15s hook with your caption') : $t('app.screens.Studio.trimmed_hook', 'Trimmed to a 15s hook')); }} />
                {[0.5, 1, 1.5, 2].map(sp => <Chip key={sp} label={`${sp}×`} active={vEdit.speed === sp} onPress={() => setVEdit(v => ({ ...v, speed: sp }))} />)}
              </View>
              {vEdit.speed !== 1 ? <Text accessibilityRole="text" style={[T.small, { marginTop: S.xs, fontWeight: '700' }]}>{`This post plays at ${vEdit.speed}×${vEdit.speed < 1 ? ' (slowed down)' : ' (sped up)'}. Tap 1× for normal speed.`}</Text> : null}
              {/* Cinema looks (VibeCinema, STUDIO-022): genre templates = original lens + speed + trim in one tap. Single-clip only, so no transitions yet. */}
              <Text style={[T.tiny, { marginTop: S.md, marginBottom: S.xs }]}>{$t("app.screens.Studio.cinema_looks", "CINEMA LOOKS")}</Text>
              <View style={{ flexDirection: 'row', gap: S.sm, flexWrap: 'wrap' }}>
                {looksNow.map(lk => <Chip key={lk.key} label={lk.name} active={look === lk.key} onPress={() => {
                  takeLook(lk);
                  show(`${lk.name}: ${lk.hint}`);
                }} />)}
              </View>
              {(local.duration ?? 0) > 0 ? <TrimBar duration={local.duration!} start={vEdit.trimStart} end={vEdit.trimEnd || local.duration!} maxLen={vidMax}
                onChange={(a, b) => setVEdit(v => ({ ...v, trimStart: a, trimEnd: b }))} /> : null}
              <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.Studio.trim", "Trim")} {vEdit.trimStart.toFixed(1)}s → {(vEdit.trimEnd || local.duration || 0).toFixed(1)}{$t("app.screens.Studio.s_of", "s of")} {(local.duration ?? 0).toFixed(1)}s</Text>
              <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginTop: S.xs }}>
                <Chip label={$t("app.screens.Studio.start_1s", "Start −1s")} onPress={() => setVEdit(v => ({ ...v, trimStart: Math.max(0, v.trimStart - 1) }))} /><Chip label={$t("app.screens.Studio.start_1s_2", "Start +1s")} onPress={() => setVEdit(v => ({ ...v, trimStart: Math.min(v.trimEnd - 1, v.trimStart + 1) }))} />
                <Chip label={$t("app.screens.Studio.end_1s", "End −1s")} onPress={() => setVEdit(v => ({ ...v, trimEnd: Math.max(v.trimStart + 1, v.trimEnd - 1) }))} /><Chip label={$t("app.screens.Studio.end_1s_2", "End +1s")} onPress={() => setVEdit(v => ({ ...v, trimEnd: Math.min(local.duration || v.trimEnd + 1, v.trimEnd + 1) }))} />
              </View>
              {toolsOn && mode === 'post' && isOnline ? <View style={{ marginTop: S.md }}>{/* R171 hands-on video tools: applied when the video is made on the server */}
                <Text style={T.tiny}>{$t("app.screens.Studio.colour_and_frame", "COLOUR AND FRAME")}</Text>
                {(['bright', 'contrast', 'saturation'] as const).map(k => <View key={k} style={{ flexDirection: 'row', alignItems: 'center', gap: S.xs, marginTop: S.xs }}>
                  <Text style={[T.small, { flex: 1 }]}>{k === 'bright' ? $t("app.screens.Studio.brightness", "Brightness") : k === 'contrast' ? $t("app.screens.Studio.contrast", "Contrast") : $t("app.screens.Studio.saturation", "Colour")} {Math.round((vEdit[k] ?? 0) * 100)}</Text>
                  <Chip label="−" onPress={() => setVEdit(v => ({ ...v, [k]: Math.max(-1, +((v[k] ?? 0) - 0.1).toFixed(1)) }))} />
                  <Chip label="+" onPress={() => setVEdit(v => ({ ...v, [k]: Math.min(1, +((v[k] ?? 0) + 0.1).toFixed(1)) }))} />
                </View>)}
                <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginTop: S.xs }}>
                  <Chip label={`${$t("app.screens.Studio.rotate", "Rotate")} ${vEdit.rotate ?? 0}°`} icon="redo" onPress={() => setVEdit(v => ({ ...v, rotate: (((v.rotate ?? 0) + 90) % 360) as 0 | 90 | 180 | 270 }))} />
                  {(['auto', 'hd', 'sd'] as const).map(q => <Chip key={q} label={q === 'auto' ? $t("app.screens.Studio.q_auto", "Quality: auto") : q === 'hd' ? $t("app.screens.Studio.q_hd", "Higher quality") : $t("app.screens.Studio.q_sd", "Smaller file")} active={(vEdit.quality ?? 'auto') === q} onPress={() => setVEdit(v => ({ ...v, quality: q }))} />)}
                </View>
              </View> : null}
              {cutsOn && mode === 'post' && isOnline ? <View style={{ marginTop: S.md }}>{/* R171: remove parts of the clip (times on the trimmed clip); applied on the ONE timeline after posting */}
                <Text style={T.tiny}>{$t("app.screens.Studio.remove_parts", "REMOVE PARTS")}</Text>
                {cuts.map((c, i) => <View key={i} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, marginTop: S.xs }}><Text style={[T.small, { flex: 1 }]}>{c.at.toFixed(1)}s → {c.until.toFixed(1)}s</Text>
                  <Chip label={$t("app.screens.Studio.keep_it", "Keep it")} onPress={() => setCuts(x => x.filter((_, j) => j !== i))} /></View>)}
                <FieldRow style={{ gap: S.xs, marginTop: S.xs }}>
                  <View style={{ flex: 1 }}><Field label={$t("app.screens.Studio.from_s", "From (s)")} value={cutFrom} onChangeText={setCutFrom} keyboardType="decimal-pad" /></View>
                  <View style={{ flex: 1 }}><Field label={$t("app.screens.Studio.to_s", "To (s)")} value={cutTo} onChangeText={setCutTo} keyboardType="decimal-pad" /></View>
                  <Btn small title={$t("app.screens.Studio.remove", "Remove")} icon="scissors" onPress={() => { const len = (vEdit.trimEnd || local.duration || 0) - vEdit.trimStart; const c = cleanCuts([...cuts, { at: Number(cutFrom.replace(',', '.')), until: Number(cutTo.replace(',', '.')) }], 0, len); if (c.length === cuts.length) return show($t("app.screens.Studio.cut_bad", "Pick a part at least 0.2 s long inside the clip"), 'err'); setCuts(c); setCutFrom(''); setCutTo(''); }} />
                </FieldRow>
              </View> : null}
              {/* #366 thumbnail picker: the frame used as the cover in grids and before play (rendered server-side) */}
              <Text style={[T.tiny, { marginTop: S.md, marginBottom: S.xs }]}>{$t("app.screens.Studio.cover_frame", "COVER FRAME")}</Text>
              <Text style={T.small}>{vEdit.coverAt == null ? 'Auto (start of the clip)' : `At ${vEdit.coverAt.toFixed(1)}s`}</Text>
              <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginTop: S.xs }}>
                <Chip label={$t("app.screens.Studio.auto", "Auto")} active={vEdit.coverAt == null} onPress={() => setVEdit(v => ({ ...v, coverAt: undefined }))} />
                {[0, 0.25, 0.5, 0.75, 1].map(f => { const end = vEdit.trimEnd || local.duration || 0; const t = Math.round((vEdit.trimStart + f * (end - vEdit.trimStart)) * 10) / 10;
                  return <Chip key={f} label={`${t.toFixed(1)}s`} active={vEdit.coverAt === t} onPress={() => setVEdit(v => ({ ...v, coverAt: t }))} />; })}
              </View>
              {mediaHelpersOn ? <><Text style={[T.tiny, { marginTop: S.md, marginBottom: S.xs }]}>{$t("app.screens.Studio.sound_clean_up", "SOUND CLEAN-UP")}</Text>
                <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>
                  {clearEditOn && !vEdit.denoise ? null : <Chip label={$t("app.screens.Studio.reduce_background_noise", "Reduce background noise")} active={!!vEdit.denoise} onPress={() => setVEdit(v => ({ ...v, denoise: !v.denoise }))} />}
                  <Chip label={$t("app.screens.Studio.even_out_the_volume", "Even out the volume")} active={vEdit.loudness === 'auto'} onPress={() => setVEdit(v => ({ ...v, loudness: v.loudness === 'auto' ? 'off' : 'auto' }))} />
                </View><Text style={T.small}>{$t("app.screens.Studio.done_on_our_servers", "Done on our servers when the video is made. Nothing is sent to anyone else.")}</Text></> : null}
              <CleanVideo edit={vEdit} file={local?.kind === 'video' ? { uri: local.uri, mime: local.mime } : null} onChange={e => setVEdit(v => ({ ...v, ...e }))} />
              <VoicePick edit={vEdit} drop={mode === 'post' && isOnline} onPick={voice => setVEdit(v => ({ ...v, voice }))} />
              <Text style={[T.tiny, { marginTop: S.md, marginBottom: S.xs }]}>{$t("app.screens.Studio.captions", "CAPTIONS")}</Text>
              <Field placeholder={$t("app.screens.Studio.caption_text_shows_on_the_video", "Caption text (shows on the video)")} value={capText} onChangeText={setCapText} maxLength={80} />
              <View style={{ flexDirection: 'row', gap: S.xs, flexWrap: 'wrap' }}>
                {(['left', 'center', 'right'] as const).map(a => <Chip key={a} label={a === 'left' ? 'Align left' : a === 'center' ? 'Centre' : 'Align right'} active={capAlign === a} onPress={() => setCapAlign(a)} />)}
                {capKinds.map(st => <Chip key={st} label={isMoving(st) ? moveName(st) : st[0].toUpperCase() + st.slice(1)} active={capStyle === st} onPress={() => setCapStyle(st)} />)}
                {[0, 2, 5, 8].map(at => <Chip key={at} label={`at ${at}s`} active={capAt === at} onPress={() => setCapAt(at)} />)}
              </View>
              <Btn small kind="ghost" icon="plus" title={$t("app.screens.Studio.add_caption", "Add caption")} style={{ marginTop: S.sm }} onPress={() => { if (!capText.trim()) return; setVEdit(v => ({ ...v, captions: [...v.captions, { text: capText.trim(), align: capAlign, at: capAt, style: capStyle }].slice(0, 20) })); setCapText(''); }} />
              {vEdit.captions.map((c, i) => <Row key={i} icon="text" title={c.text} sub={`${c.align} · ${c.style} · at ${c.at}s`} right={<Chip label={$t("app.screens.Studio.remove", "Remove")} onPress={() => setVEdit(v => ({ ...v, captions: v.captions.filter((_, j) => j !== i) }))} />} />)}
              <NotReady feature="Auto captions" why="After you post, open ••• → Edit post → Captions to generate them from the speech (when your server has it switched on) and fix any words." fallback="type captions above." />
            </Card>) : null}
          {adv('looks') ? <><Text style={[T.tiny, { marginTop: S.lg, marginBottom: S.sm }]}>{swipeOn ? lxTints : $t("app.screens.Studio.vibe_lenses", "VIBE TINTS")}</Text>
          {local ? <MoodPick mood={mood} lens={lens} allowed={lenses.filter(l => offeredFor(l.key, local?.kind)).map(l => l.key)} onPick={k => { setLens(k); setPower(1); }} /> : null}
          {trueOn ? <LookPicker uri={local?.kind === 'video' ? null : local?.uri} hue={hue} kind={catKind} value={lens} onPick={(k, a) => { setLens(k); setPower(a ?? 1); }} art={first?.file.kind === 'image' ? { uri: first.file.uri, w: first.file.width, h: first.file.height, onMade: f => putArt(tray, first.id, f, m => show(m, 'err')) } : null} strength={power} onStrength={looks && local && !(first && local.kind !== 'video' && !isNoEdit(first.edit)) ? setPower : undefined} /> : <>
          {catRow && catalog ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.xs, paddingBottom: S.sm }}>
            <Chip label={$t("app.screens.Studio.filter_all", "All")} active={!fcat} onPress={() => setFcat(null)} />
            {FCATS.filter(c => catalog.categories.includes(c)).map(c => <Chip key={c} label={c} active={fcat === c} onPress={() => setFcat(c)} />)}
          </ScrollView> : null}
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm }}>
            {(catRow ?? lenses).filter(l => offeredFor(l.key, local?.kind)).map(l => (
              <Pressable key={l.key} onPress={() => { setLens(l.key); setPower(1); }} style={{ alignItems: 'center', width: 70 }} accessibilityRole="button" accessibilityLabel={`Lens ${l.name}`} accessibilityState={{ selected: lens === l.key }}>
                <Ev motionKey="glow.lens_pick" kind="pop" when={lens === l.key} trigger={lens}><View style={[s.lensThumb, lens === l.key && { borderColor: C.violet }]}><Media uri={local?.uri} hue={hue} lens={l.key} city="CITY" h={80} radius={14} /></View></Ev>
                <Text style={[T.small, { fontSize: vfs(10), marginTop: S.xs, color: lens === l.key ? C.violet : C.inkSoft }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{l.name}</Text>
              </Pressable>))}
          </ScrollView>
          {looks && lens !== 'none' && local && !(first && local.kind !== 'video' && !isNoEdit(first.edit)) ? <View style={{ marginTop: S.sm }}><Text style={T.small}>{$t("app.screens.Studio.how_strong", "How strong")}</Text>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginTop: S.xs }}>{STRENGTHS.map(n => <Chip key={n} label={`${Math.round(n * 100)}%`} active={power === n} onPress={() => setPower(n)} />)}</View></View> : null}
          </>}
          <StyleLocks now={styleNow} onUse={takeStyle} say={(m, bad) => show(m, bad ? 'err' : 'ok')} />
          </> : null}
          {textOk && adv('layers') ? <MagicPick mode="glow" list={layers} onChange={setLayers} before={magic} max={mode === 'story' ? MAX_BLINK : MAX_DROP} teenPublic={so.privacy.teenSpace && audience === 'public'} place={place}
            onLens={k => { if (lenses.some(l => l.key === k) && offeredFor(k, local?.kind)) { setLens(k); setPower(1); } }} onError={m => show(m, 'err')} /> : null}
          {textOk && adv('layers') ? <LayerEditor use={mode === 'story' ? 'blink' : 'post'} held={held} color={styleColor || undefined} list={layers} onChange={setLayers} max={mode === 'story' ? MAX_BLINK : MAX_DROP} teenPublic={so.privacy.teenSpace && audience === 'public'} onError={m => show(m, 'err')} /> : null}
          {drawOk && adv('draw') ? <><Text style={[T.tiny, { marginTop: S.md }]}>{$t("app.screens.Studio.drawing", "DRAWING")}</Text><DrawPad strokes={drawing} onChange={setDrawing} /></> : null}
        </>) : (
          <View style={{ flexDirection: 'row', gap: S.sm, marginTop: S.md }}>{(swipeOn ? BGS.map(x => x === '#14B88D' ? '#38BDF8' : x) : BGS).map(b => <Pressable accessibilityRole="button" key={b} onPress={() => setBg(b)} accessibilityLabel={`Background ${b}`} style={[s.swatch, { backgroundColor: b }, swipeOn && { borderWidth: 1, borderColor: C.line }, bg === b && { borderColor: swipeOn ? C.violet : C.lime, borderWidth: 3 }]} />)}</View>
        )}

        {captionUp || quick ? null : captionBox}
        {tools('more', 'gear', $t("app.screens.Studio.more_tools", "More"), [['words', $t("app.screens.Studio.tool_words", "Help with words"), mode === 'post' || sugOn], ['about', mode === 'story' ? $t("app.screens.Studio.tool_timer", "How long it stays") : $t("app.screens.Studio.tool_about", "Mood, poll, sound"), true], ['canvas', $t("app.screens.Studio.tool_canvas", "Audio and big caption"), canvasOn && mode === 'post' && isOnline], ['studio', $t("app.screens.Studio.tool_studio", "Studio"), true]])}
        {simple && adv('studio') ? <Chip label={$t("app.screens.Studio.studio_memes_sounds_more", "Studio · memes, sounds & more")} icon="palette" onPress={() => navigation.navigate('StudioHub')} /> : null}
        {adv('words') && mode === 'post' ? <WriteHelp idea={text} kinds={['caption', 'description', 'title']} use={$t("app.screens.Studio.use_text", "Add to my text")} onUse={v => { setText(x => (x.trim() ? `${x.trimEnd()}\n\n${v}` : v).slice(0, 2200)); setAiText(true); }} /> : null}
        {tags.length ? <Mo motionKey="glow.r72_create_make_hashtag_suggest_fan" trigger={tags.length}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginTop: -4, marginBottom: S.sm }}>{tags.map(t => <Tag key={t} label={t} color={t.startsWith('@') ? C.pink : C.violet} bg={t.startsWith('@') ? C.pinkSoft : C.violetSoft} />)}</View></Mo> : null}
        {tagOffer.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginBottom: S.sm }}>{tagOffer.map(t => <Chip key={'m' + t} label={t} onPress={() => setText(addTag(text, t, capMax))} />)}</View> : null}
        {faceNudgeOn && shouldNudge(faces, text) ? <View style={{ flexDirection: 'row', marginBottom: S.sm }}><Chip label={$t('app.screens.Studio.face_nudge', '{n} people in this photo. Tag them?').replace('{n}', String(faces))} onPress={() => setText((text.trimEnd() + ' @').slice(0, capMax))} /></View> : null}
        {adv('words') && sugOn ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginBottom: S.sm }}>
          <Chip label={$t('app.screens.Studio.reel_suggest', 'Suggest hashtags and captions')} onPress={askSug} />
          {sug?.hashtags.map(t => <Chip key={'s' + t} label={t} onPress={() => setText(addTag(text, t, capMax))} />)}
          {sug?.captions.map(c => <Chip key={'c' + c} label={c} onPress={() => setText((c + ' ' + text).slice(0, capMax))} />)}
        </View> : null}

        <Card>
          <Mo motionKey="glow.r72_create_make_location_pin_drop" trigger={place}><Row icon="pin" title={place || 'Add location'} sub={place ? 'Tap to change' : 'Optional: search or use your area'} onPress={() => setLocOpen(true)} /></Mo>
          {place ? <MapPreview lat={coords?.lat ?? null} lng={coords?.lng ?? null} name={place} h={120} /> : null}
          <LocationPicker visible={locOpen} onClose={() => setLocOpen(false)} current={place ? { place, lat: coords?.lat ?? null, lng: coords?.lng ?? null, approximate: true } : null}
            onPick={(p: PickedPlace | null) => { setPlace(p?.place ?? ''); setCoords(p && p.lat != null && p.lng != null ? { lat: p.lat, lng: p.lng } : null); }} />
          {!adv('about') ? null : mode !== 'story' ? (<>
            {moods.length ? <Text style={[T.tiny, { marginBottom: S.sm }]}>{$t("app.screens.Studio.mood_tag", "MOOD TAG")}</Text> : null}
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginBottom: S.sm }}>{moods.map(m => <Chip key={m.key} label={m.label} active={mood === m.key} onPress={() => setMood(simple && mood === m.key ? '' : m.key)} />)}</View>
            <Text style={[T.tiny, { marginBottom: S.sm }]}>{$t("app.screens.Studio.mini_vote_optional_poll", "MINI VOTE (OPTIONAL POLL)")}</Text>
            <Field placeholder={$t("app.screens.Studio.question_e_g_dosa_or_idli", "Question (e.g. Dosa or idli?)")} value={pollQ} onChangeText={setPollQ} maxLength={80} />
            <Field placeholder={$t("app.screens.Studio.options_comma_separated_2_4", "Options, comma separated (2–4)")} value={pollO} onChangeText={setPollO} />
            <QuizPick options={pollO.split(',').map(x => x.trim()).filter(Boolean).slice(0, 4)} right={quizRight} why={quizWhy} onRight={setQuizRight} onWhy={setQuizWhy} />
            {linksOn ? <Field label={$t("app.screens.Studio.web_link", "Website or link (optional)")} placeholder={$t("app.screens.Studio.https", "https://")} value={webLink} onChangeText={setWebLink} autoCapitalize="none" keyboardType="url" maxLength={500} /> : null}
            <Field label={$t("app.screens.Studio.collab_drop_co_creator_id", "Collab Drop — co-creator @ID")} placeholder="@name" value={collab} onChangeText={t => setCollab(t.trim().toLowerCase())} autoCapitalize="none" />
            <ProductTagPicker value={shopTags} onChange={setShopTags} />
            <DishPicker value={dish} onChange={setDish} />
            {soundsOn ? (<>
              <Text style={[T.tiny, { marginBottom: S.sm }]}>{$t("app.screens.Studio.sound", "SOUND")}</Text>
              {soundPick ? (
                <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, flexWrap: 'wrap' }}>
                  <Chip icon="music" label={soundPick.artist ? `${soundPick.title} · ${soundPick.artist}` : soundPick.title} active />
                  <Btn small kind="ghost" title={$t("app.screens.Studio.change", "Change")} onPress={() => navigation.navigate('Audio')} />
                  <Btn small kind="ghost" title={$t("app.screens.Studio.remove", "Remove")} onPress={() => useSoundPick.getState().set(null)} />
                </View>
              ) : <Btn small kind="ghost" icon="music" title={$t("app.screens.Studio.add_a_sound_from_the_library", "Add a sound from the library")} onPress={() => navigation.navigate('Audio')} />}
              <Text style={[T.small, { marginTop: S.xs }]}>{$t("app.screens.Studio.pick_a_sound_in_sound_booth_use_this_sou", "Pick a sound in Sound Booth → “Use this sound”, then come back here. It's linked to your Drop and counted on the sound's page.")}</Text>
            </>) : null}
          </>) : (<>
            <Text style={[T.tiny, { marginBottom: S.sm }]}>{$t("app.screens.Studio.blink_timer", "BLINK TIMER")}</Text>
            {chainOf ? <Text style={[T.small, { color: linkInk() }]}>{$t("app.screens.Studio.adding_your_frame_to_a_blink_chain_it_la", "Adding your frame to a Blink Chain — it lasts as long as the chain.")}</Text>
              : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{hourOpts.map(h => <Chip key={h} icon="clock" label={`${h}h`} active={hoursOk === h} onPress={() => setHours(h)} />)}</View>}
            {limOn && limCan ? <LimitPick value={lim} onChange={setLim} /> : null}
            {chainsOn && !chainOf && isOnline ? <Row icon="link" title={$t("app.screens.Studio.open_as_a_blink_chain", "Open as a Blink Chain")} sub={$t("app.screens.Studio.friends_can_add_their_own_frame_it_plays", "Friends can add their own frame — it plays as one group Blink")} right={<Toggle value={chainOpen} onChange={setChainOpen} label={$t("app.screens.Studio.open_as_a_blink_chain", "Open as a Blink Chain")} />} /> : null}
          </>)}
        </Card>

        {adv('canvas') && canvasOn && mode === 'post' && isOnline ? <Card style={{ marginTop: S.md }}>
          <Text style={[T.tiny, { marginBottom: S.sm }]}>{$t("app.screens.Studio.canvas_layers", "CANVAS LAYERS")}</Text>
          <Row icon="music" title={canvasAudio ? canvasAudio.name : 'Add an audio layer'} sub={$t("app.screens.Studio.your_own_voice_or_a_track_you_have_right", "Your voice or a licensed track · 90s max")} right={canvasAudio
            ? <Pressable hitSlop={{ top: 10, bottom: 10, left: 12, right: 12 }} accessibilityRole="button" onPress={() => setCanvasAudio(null)} accessibilityLabel={$t("app.screens.Studio.remove_audio", "Remove audio")}><Icon name="close" size={18} color={C.inkSoft} /></Pressable>
            : <Btn small kind="ghost" title={$t("app.screens.Studio.pick", "Pick")} onPress={async () => { const r = await DocumentPicker.getDocumentAsync({ type: 'audio/*', copyToCacheDirectory: true }); const a = !r.canceled ? r.assets[0] : null; if (a) setCanvasAudio({ uri: a.uri, name: a.name, mime: a.mimeType ?? 'audio/mpeg' }); }} />} />
          <Row icon="text" title={$t("app.screens.Studio.caption_layer", "Caption layer")} sub={$t("app.screens.Studio.big_styled_text_over_your_photo_or_video", "Big styled text over your photo or video")} right={<Toggle value={capOn} onChange={setCapOn} label={$t("app.screens.Studio.caption_layer", "Caption layer")} />} />
          {capOn ? <><Field placeholder={$t("app.screens.Studio.up_to_120_characters", "Up to 120 characters")} value={canvasCap} onChangeText={setCanvasCap} maxLength={120} />
            <View style={{ flexDirection: 'row', gap: S.sm }}>{[...brand, ...['#FFFFFF', '#2FB67C', '#FFC23D', '#FF6B4A', '#5B4CF5'].filter(c => !brand.includes(c))].map(c => <Pressable accessibilityRole="button" key={c} onPress={() => setCapColor(c)} accessibilityLabel={`${$t("app.lib.colourName.caption", "Caption colour")}: ${colourName(c)}`} accessibilityState={{ selected: capColor === c }} hitSlop={{ top: 8, bottom: 8, left: 4, right: 4 }} style={{ width: 30, height: 30, borderRadius: 15, backgroundColor: c, borderWidth: capColor === c ? 3 : 1, borderColor: capColor === c ? C.ink : C.line }} />)}</View></> : null}
        </Card> : null}

        <Text style={[T.tiny, { marginTop: S.lg, marginBottom: S.sm }]}>{$t("app.screens.Studio.who_sees_it", "WHO SEES IT")}</Text>
        <TourSpot id={mode === 'story' ? 'blinks.who' : 'glow.who'}><Mo motionKey="glow.r72_create_make_audience_switch_slide" trigger={audience}><View style={{ flexDirection: 'row', gap: S.sm, flexWrap: 'wrap' }}>
          <Chip icon="globe" label={simple ? $t("app.screens.Studio.everyone", "Everyone") : mode === 'story' ? 'Public' : 'Glow + website'} active={audience === 'public'} onPress={() => choose('public')} />
          <Chip icon="heart" label={simple ? $t("app.screens.Studio.close_friends", "Close friends") : $t("app.screens.Studio.circle_only", "Circle only")} active={audience === 'circle'} onPress={() => choose('circle')} />
          {mode !== 'story' ? <Chip icon="lock" label={simple ? $t("app.screens.Studio.only_me", "Only me") : $t("app.screens.Studio.quiet_share", "Quiet share")} active={audience === 'quiet'} onPress={() => setAudience('quiet')} /> : null}
          {(chosenOk || audience === 'chosen') && !chainOf ? <Chip icon="user" label={`${$t("app.screens.Studio.chosen", "Chosen people")}${chosen.people.length ? ` (${chosen.people.length})` : ''}`} active={audience === 'chosen'} onPress={() => choose('chosen')} /> : null}
          {mode !== 'story' && membersOk ? <Chip icon="star" label={$t("app.r105.members", "Members")} active={audience === 'members'} onPress={() => choose('members')} /> : null}
        </View></Mo></TourSpot>
        {simple && audience === 'public' && mode !== 'story' ? <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.Studio.everyone_why", "Anyone in LoopVib and on the LoopVib website can see it.")}</Text> : null}
        {tryOk ? <TrialToggle value={trial} onChange={setTrial} /> : null}
        {audience === 'chosen' ? <ChosenPicker value={chosen} onChange={setChosen} /> : null}
        {audience === 'members' && membersOk ? <View style={{ flexDirection: 'row', gap: S.sm, flexWrap: 'wrap', marginTop: S.sm }}>
          <Chip label={$t("app.r105.any_member", "Any member")} active={!minTier} onPress={() => setMinTier(null)} />
          {myTiers.map(t => <Chip key={t.id} label={`${t.name}+`} active={minTier === t.id} onPress={() => setMinTier(t.id)} />)}</View> : null}
        {simple && mode !== 'story' && isOnline && (schedOn || audience !== 'chosen') ? <Card style={{ marginTop: S.md }}><Row icon="clock" title={hushShown() ? $t("app.screens.Studio.tool_later", "Schedule, or send to a chat") : $t("app.screens.Studio.schedule", "Schedule")} sub={schedAt ? fmt(schedAt) : toChat && audience !== 'chosen' ? $t("app.screens.Studio.also_send_to_a_chat", "Also send to a chat") : undefined} onPress={() => { setOpen(null); setTool(x => (x === 'later' ? null : 'later')); }} /></Card> : null}
        {adv('later') && mode !== 'story' && isOnline && hushShown() && audience !== 'chosen' ? <Card style={{ marginTop: S.md }}><Row icon="chat" title={$t("app.screens.Studio.also_send_to_a_chat", "Also send to a chat")} sub={$t("app.screens.Studio.post2chat_after_publishing", "Post2Chat after publishing")} right={<Toggle value={toChat} onChange={setToChat} label={$t("app.screens.Studio.also_send_to_chat", "Also send to chat")} />} /></Card> : null}
        {adv('later') && mode !== 'story' && schedOn && isOnline ? <Card style={{ marginTop: S.md }}>
          <Ev motionKey="glow.schedule_post" kind="pop" when={!!schedAt} trigger={schedAt}><Row icon="clock" title={schedAt ? `Goes live ${fmt(schedAt)}` : 'Schedule for later'} sub={schedAt ? 'Only you can see it until then' : `Pick a time up to ${schedMax} days ahead`} right={schedAt ? <Btn small kind="ghost" title={$t("app.screens.Studio.now", "Now")} onPress={() => setSchedAt(null)} /> : undefined} /></Ev>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginTop: S.sm }}>{schedulePresets(schedMax).map(x => <Chip key={x.label} label={x.label} active={schedAt === x.at} onPress={() => setSchedAt(x.at)} />)}</View>
        </Card> : null}
      </Screen><FixedFooter>{(simple ? (x: React.ReactNode) => x : wrapFoot)(<>{rulesOn && (!simple || !!tool) ? <Btn kind="ghost" iconOnly={narrow} icon="eye" title={$t("app.screens.Studio.preview", "Preview")} onPress={openPreview} /> : null}<Ev motionKey="glow.publish" kind="pop" when={busy} trigger={busy} style={{ flex: 1 }}><Btn title={busy ? (prog != null && prog < 1 ? `Uploading ${Math.round(prog * 100)}%…` : 'Publishing…') : simple && !schedAt ? $t("app.screens.Studio.share", "Share") : mode === 'story' ? `Share story · ${hoursOk}h` : schedAt ? 'Schedule' : 'Publish'} icon="send" disabled={busy} onPress={goShare} /></Ev></>)}</FixedFooter>
      {after}
    </FooterHost>
  );
}
const s = liveSheet(() => StyleSheet.create({
  thought: { minHeight: 260, padding: S.xl, justifyContent: 'center', borderRadius: 26 }, thoughtT: { color: '#fff', fontSize: vfs(22), fontWeight: '700', letterSpacing: -0.5, lineHeight: 29 },
  storyText: { position: 'absolute', top: '40%', left: 20, right: 20, color: '#fff', fontWeight: '700', fontSize: vfs(26), textAlign: 'center', textShadowColor: 'rgba(0,0,0,.4)', textShadowRadius: 8 },
  coverRow: { flexDirection: 'row', alignItems: 'center', gap: S.md },   // owner 29 Dec: the colour cover is a small preview tile, not a full-height block
  coverTileText: { fontWeight: '700', fontSize: vfs(COVER_TILE.text), textAlign: 'center' },
  lensThumb: { width: 66, height: 80, borderRadius: 16, borderWidth: 2.5, borderColor: 'transparent', overflow: 'hidden' },
  swatch: { width: 40, height: 40, borderRadius: 14, borderWidth: 2, borderColor: 'transparent' },
}));


/** EM-13-062 audio Blinks: record (up to the admin voice-note limit) and post it as a Blink (uploaded like any media; the viewer plays it). */
function VoiceBlink({ text, hue, hours, close, onDone, onError }: { text: string; hue: number; hours: number; close: boolean; onDone: () => void; onError: (m: string) => void }) {
  const [busy, setBusy] = useState(false);
  const { useVoiceRecorder } = require('../chat/VoiceNote');
  const rec = useVoiceRecorder(async (f: { uri: string; durationSec: number }) => {
    if (!text.trim()) return onError('Add a line of text first — it shows on the story');
    setBusy(true);
    try {
      const up = await uploadMedia(f.uri, 'audio/mp4', 'blink.m4a');
      const sp = await call<any>('POST', '/sparks', { text: text.trim(), hue, mediaUrl: up.url, hours, close });
      useSocial.setState(s => ({ sparks: [sp, ...s.sparks.filter(x => x.id !== sp.id)] })); onDone();
    } catch (e: any) { onError(e?.message ?? 'Could not post the voice story'); } finally { setBusy(false); }
  }, onError);
  return <Btn small kind="ghost" icon="music" style={{ marginTop: S.sm }} disabled={busy} title={busy ? 'Posting…' : rec.on ? 'Stop and post voice story' : 'Record a voice story'} onPress={() => (rec.on ? rec.stop(true) : rec.start())} />;
}

/** #366: a cover frame outside the (re)trimmed clip is dropped so the server picks the default. */
const withCover = (v: VideoEdit): VideoEdit => (v.coverAt != null && (v.coverAt < v.trimStart || v.coverAt > v.trimEnd) ? { ...v, coverAt: undefined } : v);
