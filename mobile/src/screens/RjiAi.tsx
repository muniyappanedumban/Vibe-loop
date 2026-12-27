// RAJI (owner GO 12 Dec): the assistant's chat, settings and plans screens. Skyline tokens when features.skyline is on; today's look otherwise.
// Everything is OFF until features.rji is on, and each engine has its own switch; the server answers 404 then and the screen says so.
// Replies are labelled automated. Nothing here sends, publishes or pays: actions are drafts the person approves.
import { RajiFestLine } from '../components/FestivalDay';
import { rupees as amount, date, dateTime } from '../lib/locale';
import { vfs, vsp } from '../theme/tokens';
import { plainState, plainKind } from '../lib/plainState';
import { CHero } from '../ads/cLook';
import { TourSpot } from '../components/Tour';
import { RajiHero } from '../components/RajiHero';
import { openPaymentResult } from '../lib/payResult';
import { payTitle, usePayShown } from '../lib/payShown';
import { FamilyControls } from '../components/ScamShield';
import { PromoSlot } from '../components/PromoSlot';
import { doAsk } from '../lib/playingNow';
import { hushShown } from '../lib/sides';
import { openRoute } from '../lib/guard';
import { RajiSources } from '../components/RajiSources';
import { RajiWait } from '../components/RajiWait';
import { PlayPlans } from '../components/PlayPlans';
import { PartsOffer } from '../components/PayParts';
import type { Source } from '../lib/rajiTrust';
import { ruleLine, askable, planWords, STARTERS } from '../lib/raji';
import { recentWhy } from '../lib/push';
import { useRajiHere } from '../lib/rajiHere';
import { useSimple } from '../lib/simple';
import { sectionOn } from '../lib/sectionSwitches';
import { RjiOutreachEntry } from './RjiOutreach';
import { RajiCrewEntry } from './RajiCrew';
import { RjiMoreEntries } from './RjiMore';
import { useWakeWord } from '../lib/rjiWake';
import { RajiOwnWords } from '../components/RajiOwnWords';
import { step, canUndo, optionNames, word, type Plan } from '../lib/rjiDoIt';
import { RajiAsk } from './RajiAsk';
import { RjiCreateEntry } from './RjiCreate';
import { RjiLeadsCard } from './RjiLeads';
import { AskFacts, AskUnsure, Receipts } from '../components/RajiYes';
import { HoldDoor } from '../components/engines/live27/craft';
import { yesBody } from '../lib/rajiYes';
import { MoreFields, NO_MORE, TaskList, WaitFor, taskOften, taskState, type TaskExtra } from '../components/RajiTaskList';
import { RajiLifeEntry } from './RajiLife';
import { t as $t, useSwitch } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { isDefault } from '../lib/assistantLabel';
import { useAssistant } from '../lib/useAssistant';
import { inkOn } from '../lib/contrast';
import { linkLine, limitLine, limitPaise, taskOk, type Linked, type Limit } from '../lib/rajiLinks';
import { useFocusEffect, useNavigation, useRoute } from '@react-navigation/native';
import { OpenInPlayer } from '../components/OpenInPlayer';
import { Share, View, ScrollView, Linking, Platform } from 'react-native';
import { syncAlways, setupNow, modelReady } from '../lib/rjiAlways';
import { Screen, Header, Btn, Chip, Field, Row, ToggleRow, Tag, useToast, LoadState } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { FieldRow } from '../components/FieldRow';
import { Card, Text, Head, Care } from './rjiKit';
import { C, S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { useConfig, loadConfig, shownLang, useFeature } from '../lib/config';
import { useSkyline } from '../theme/skylineHooks';
import * as Speech from 'expo-speech';
import { useVoiceRecorder } from '../chat/VoiceNote';
import { uploadMedia } from '../lib/uploads';
import { PersonPick } from '../components/PersonPick';
import { nextFor, picsOf, type Who } from '../lib/people';
import { usePeople } from '../lib/usePeople';
import { pickMedia } from '../lib/media';
import * as Clipboard from 'expo-clipboard';
import * as RjiLocal from '../lib/rjiLocal';
import { careLine } from '../lib/rajiCare';
import { lastAsk, savedPair, tempTurns } from '../lib/rajiChat';
import { RAJI_LANGS } from '../lib/speechLang';
import { turnOn } from '../lib/rajiSwitch';
import { adGoals, approvals, assistKinds, campState, change, checkKinds, clipState, docNames, foundIn, isOn, levelName, mayGroups, modeName, ruleWords, starters, tabs, times, toneNames, waitName, whenName, xlateKinds, type Approval } from '../lib/rajiWords';
import { suggestCategory } from '../lib/ticketCategory';
import { ContactRows, type Channels } from '../components/ContactRows';
import { confirm } from '../lib/dialog';
import { saveFile } from '../lib/savePng';
import { talkOn } from './RajiTalk';
import { RajiHelpMore } from './RajiHelpMore';
import { KeepLine, RajiFault, RajiLinesLeft, RajiManyLangs, RajiMarks } from './RajiMind';
import { changes, type Mark } from '../lib/textMarks';
import { fromRji } from '../lib/clearSound';
import { setSound, soundCfg, useSoundPrefs } from '../lib/soundPrefs';
import { AudioPlayer } from '../components/AudioPlayer';
import { AnswerMarks, AskHelp, HandNote, TrustStep, UndoLine } from '../handy/live/Raji';
import { answeredRaji } from '../handy/store';

type Trust = { sources?: Source[]; agree?: boolean; unsourced?: boolean };
type Reply = Trust & { text: string; label: string; intent: string; source: string; model: string | null; actions: { label: string; route?: string; url?: string; android?: string | null; ios?: string | null; topic?: string }[]; topic?: { key?: string; picked?: boolean } };
type Line = { from: 'user' | 'rji'; text: string; label?: string; source?: string; actions?: Reply['actions']; topic?: Reply['topic'] } & Trust;
type Status = { on: boolean; name: string; tier?: string; stopped?: boolean; ownAiOff?: boolean; engines?: Record<string, boolean>; features?: Record<string, { name: string; value: string | number; used: number; engineOn: boolean }>; settings?: Settings };
type Settings = { awayText?: string; switches: Record<string, boolean>; approval: 'suggest' | 'approve' | 'chat' | 'auto'; paused: boolean; lang: string; voice: string; model: string; autoDetect?: boolean; saveVoiceTranscripts?: boolean; speechRate?: number; wakeWord?: boolean; memoryDays?: number };
type Speak = { engine: 'server' | 'device' | 'none'; url?: string; text?: string; lang: string; rate?: number };
type VoiceTurn = { heard: string; heardLang?: string; conversationId: string | null; reply: Reply | null; speak: Speak | null; stored: boolean; message?: string };
type Plans = { needsPlan?: boolean; mine: { tier: string; name: string; paid: { tier: string; endsAt: number; source: string } | null; bundled: string | null }; note: string; tiers: { tier: string; name: string; month: number; quarter?: number; year: number; trialDays: number; blurb: string; features: Record<string, string | number> }[] };
const rupees = (m: number) => amount(m || 0);

function useSky() { const sky = useSkyline('glow'); return { sky, accent: sky?.c.accent ?? C.violet, ink: sky?.c.ink ?? C.ink, soft: sky?.c.inkSoft ?? C.inkSoft, surface: sky?.c.surface ?? C.surface, radius: sky?.radius.card ?? 16 }; }

/** One RAJI page (owner, 15 Dec). While RAJI chat is on, every "Ask RAJI" door opens the RAJI home and its one daily count; only "Show" under an answer opens
 *  the full answer. While chat is off, RAJI 1.0 is that one page. */
/** The web app while RAJI is off there. Settings stay open, so the person can turn it on again. */
function WebOff({ navigation }: any) {
  const admin = useConfig(x => (x.cfg as any).rajiWeb?.admin === true);
  return <Screen><Header title={$t("app.screens.RjiAi.rji_ai", "RAJI")} /><Text style={T.small}>{admin ? $t('app.screens.RjiAi.web_mine_off', 'You turned RAJI off on the web. Turn it on again in RAJI settings.') : $t('app.screens.RjiAi.web_off', 'RAJI is in the LoopVib phone app. It is not open on the web yet.')}</Text>
    {admin ? <Btn style={{ marginTop: 12 }} title={$t('app.screens.RjiAi.open_settings', 'RAJI settings')} onPress={() => navigation.navigate('RjiSettings')} /> : null}</Screen>;
}
export function RajiDoor(p: any) {
  const chat = useConfig(x => (x.cfg.features as any).rji === true && (x.cfg.features as any).rjiChat === true);
  const here = useRajiHere(); if (!here) return <WebOff navigation={p.navigation} />;
  return chat && p.route?.params?.full !== true ? <RjiAi {...p} /> : <RajiAsk {...p} />;
}

export function RjiAi({ navigation, route }: any) {
  const loop = useSwitch('loopLook');      // LoopVib look: the page of the newest package; everything on it stays
  const plans = usePayShown('rji');
  const as = useAssistant();      // the name, version and line the admin set (lib/assistantLabel)
  const rjiOn = useConfig(x => (x.cfg.features as any).rji === true); const on = useConfig(x => (x.cfg.features as any).rji === true && (x.cfg.features as any).rjiChat === true);
  const k = useSky(); const { toast, show } = useToast();
  const bizOn = useConfig(c => (c.cfg.features as any).rajiBusiness === true);   // RAJI for business (OFF)
  const raji01 = useConfig(c => (c.cfg.features as any).raji01 === true);   // RAJI 1.0 questions (OFF): one entry here, no floating button
  const simple = useSimple();
  const compact = useFeature('lookCompact');      // 19 Dec compact look: one ask bar with the mic inside (lookCompact OFF = today)
  const [st, setSt] = useState<Status | null>(null); const [cid, setCid] = useState<string | null>(null); const [lines, setLines] = useState<Line[]>([]); const [txt, setTxt] = useState<string>(typeof route?.params?.text === 'string' ? route.params.text : ''); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  const loadSt = () => { if (on) call<Status>('GET', '/rji/status').then(setSt).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb1', 'Could not load'))); };
  useFocusEffect(React.useCallback(loadSt, [on]));      // also on the way back from RAJI settings: what was switched on there counts at once
  const why = recentWhy(); const here = useRajiHere(); const talk = useConfig(x => talkOn(x.cfg.features));
  const [temp, setTemp] = useState(false); const [editing, setEditing] = useState(false); const turn = React.useRef(0);      // turn: an answer that comes after Stop or a new chat is dropped
  useEffect(() => { const c = route?.params?.cid; if (!on || typeof c !== 'string') return; const me = ++turn.current; call<{ messages: { from: string; text: string }[] }>('GET', `/rji/conversations/${encodeURIComponent(c)}`).then(r => { if (me !== turn.current) return; setCid(c); setLines(r.messages.map(m => ({ from: m.from === 'user' ? 'user' as const : 'rji' as const, text: String(m.text ?? '') }))); }, e => setErr(e?.message ?? $t('app.screens.RjiAi.fb2', 'Could not load'))); }, [on, route?.params?.cid]);      // a saved chat opened from a folder goes on where it was
  const rest = React.useRef<string[]>([]);      // Handy answers (OFF): the questions that are still to come, one at a time
  const stop = () => { turn.current++; rest.current = []; Speech.stop(); setBusy(false); };
  const fresh = (asTemp: boolean) => { stop(); setLines([]); setCid(null); setTemp(asTemp); setEditing(false); setTxt(''); setErr(null); setHeardUrl(null); };
  const askNew = async (asTemp: boolean) => { if (temp && lines.length && !(await confirm({ title: $t('app.screens.RjiAi.temp_leave', 'Leave this temporary chat?'), message: $t('app.screens.RjiAi.temp_leave_sub', 'It was not saved, so it cannot be opened again.'), ok: $t('app.screens.RjiAi.new_chat', 'New chat') }))) return; fresh(asTemp); };
  const send = (text?: string, notifyWhy?: string, again = false, topic?: string) => { const t = (text ?? txt).trim(); if (!t || busy) return; const me = ++turn.current, live = () => me === turn.current;
    const redo = (again || editing) && !temp && !!cid && savedPair(lines); const base = again || editing ? lines.slice(0, Math.max(0, lastAsk(lines))) : lines;
    setBusy(true); setTxt(''); setEditing(false); setErr(null); voiceAgain.current = null; Speech.stop(); setLines([...base, { from: 'user', text: t }]);
    // The model on this phone (lib/rjiLocal) answers when the server has no model, or when there is no internet. Nothing is sent anywhere then.
    // Words about self-harm or violence (lib/rajiCare): the care answer first, whatever answers after it. With 112 the small model on this phone says nothing: it can't be told to leave treatment out.
    const care = careLine(t, shownLang(useConfig.getState().cfg), useConfig.getState().cfg.careRead);
    const onPhone = () => care?.how === 'care' || care?.numbers[0] === '112' ? Promise.resolve(null) : RjiLocal.answer([...base, { from: 'user' as const, text: t }].filter(x => x.from === 'user' || x.from === 'rji').map(x => ({ from: x.from as 'user' | 'rji', text: x.text })));
    const showPhone = (a: string | null) => live() && setLines(l => [...l, { from: 'rji', text: [care?.text, a].filter(Boolean).join('\n\n'), label: a ? 'RAJI · on this phone' : 'RAJI', source: a ? 'phone' : 'rules', actions: care?.actions ?? [] }]);
    // One door: with RAJI 1.0 on, the fixed rules (refusals, fixed answers, near me, makers) speak first; the rest goes to the chat as before.
    const rules = !topic && raji01 && askable(t) ? call<any>('POST', '/raji/ask', { text: t, rulesOnly: true, ...(notifyWhy ? { notifyWhy } : {}) }).then(a => ruleLine(a, t, $t)).catch(() => null) : Promise.resolve(null);
    rules.then(rl => { if (!live()) return; if (rl) { setLines(l => [...l, { from: 'rji', text: rl.text, label: rl.label, source: 'rules', actions: rl.actions }]); return; }
    return call<{ conversationId: string; reply: Reply }>('POST', '/rji/chat', { ...(temp ? { text: t, temporary: true, turns: tempTurns(base) } : { text: t, conversationId: cid, ...(redo ? { redo: true } : {}) }), ...(topic ? { topic } : {}) }, 60000).then(async r => { if (!live()) return; setCid(r.conversationId);
      const a = r.reply.intent === 'nomodel' ? await onPhone() : null;
      if (a || (care && r.reply.intent === 'nomodel')) showPhone(a); else if (live()) setLines(l => [...l, { from: 'rji', text: r.reply.text, label: r.reply.label, source: r.reply.source, actions: r.reply.actions, sources: r.reply.sources, agree: r.reply.agree, unsourced: r.reply.unsourced, topic: r.reply.topic }]); })
      .catch(async e => { const a = await onPhone(); if (a || care) showPhone(a); else if (live()) { rest.current = []; setErr(e?.message ?? $t('app.screens.RjiAi.fb3', 'Not sent. Please try again.')); } }); }).finally(() => { if (live()) setBusy(false); }); };
  useEffect(() => { if (!busy && rest.current.length) send(rest.current.shift()); }, [busy]);
  const saveOn = useConfig(x => (x.cfg.features as any).rajiSaveAnswer === true);
  const saveAs = async (i: number, as: 'pdf' | 'xlsx') => {
    try {
      const r = await call<{ file: string; ext: string; mime: string }>('POST', '/rji/answer/file', { text: lines[i].text.slice(0, 20000), title: lines.slice(0, i).reverse().find(x => x.from === 'user')?.text.slice(0, 120) ?? '', as }, 30000);
      if (await saveFile(r.file, `raji-${Date.now()}`, r.ext, r.mime)) show($t('app.screens.RjiAi.saved', 'Saved'));
    } catch (e: any) { show(e.message, 'err'); }
  };
  const copy = (t: string) => Clipboard.setStringAsync(t).then(() => show($t('app.screens.RjiAi.copied', 'Copied'))).catch(() => {});
  const voiceOn = useConfig(x => (x.cfg.features as any).rjiVoice === true); const [heardUrl, setHeardUrl] = useState<string | null>(null);
  const voiceAgain = React.useRef<{ uri: string; durationSec: number } | null>(null);      // a recording that was not sent: kept, so nobody has to say it twice
  const voiceTurn = async (f: { uri: string; durationSec: number }) => { setBusy(true); setErr(null); voiceAgain.current = null;
    try { const up = await uploadMedia(f.uri, 'audio/m4a', 'voice.m4a'); const r = await call<VoiceTurn>('POST', '/rji/voice/turn', { url: up.url, conversationId: cid });
      if (!r.reply) { setErr(r.message ?? $t('app.screens.RjiAi.fb4', 'Not heard')); return; }
      if (r.conversationId) setCid(r.conversationId);
      setLines(l => [...l, { from: 'user', text: r.heard }, { from: 'rji', text: r.reply!.text, label: r.reply!.label, source: r.reply!.source, actions: r.reply!.actions, sources: r.reply!.sources, agree: r.reply!.agree, unsourced: r.reply!.unsourced, topic: r.reply!.topic }]);
      if (r.speak?.engine === 'device' && r.speak.text) Speech.speak(r.speak.text, { language: r.speak.lang, rate: r.speak.rate ?? 1 });
      else if (r.speak?.engine === 'server' && r.speak.url) setHeardUrl(r.speak.url);
    } catch (e: any) { voiceAgain.current = f; setErr(e?.message ?? $t('app.screens.RjiAi.fb5', 'Not sent. Please try again.')); } finally { setBusy(false); } };
  const rec = useVoiceRecorder(voiceTurn, m => setErr(m));
  // A phone action from RAJI is a link the person taps; nothing opens by itself. iOS has no alarm link: RAJI offers its reminder instead.
  const openAction = (a: Reply['actions'][number]) => {
    if (a.topic) { const q = lines[lastAsk(lines)]?.text; if (q) send(q, undefined, true, a.topic); return; }      // "is it one of these?": the same question again, with the topic the person picked
    const ask = (a as any).sound; if (ask) {   // clear sound: changed only by this tap, only what the admin and the person allow; else their own page
      const next = fromRji(soundCfg(), useSoundPrefs.getState().p, ask); if (next) { setSound(next); show($t('app.screens.RjiAi.sound_changed', 'Sound changed')); return; } navigation.navigate('SoundSettings'); return; }
    const pl = (a as any).player; if (pl) {   // the player: the same rules as sound, one tap at a time
      const r = doAsk(pl); if (r === 'tone' && soundCfg()?.watch) { setSound({ ...useSoundPrefs.getState().p, tone: pl.tone }); show($t('app.screens.RjiAi.sound_changed', 'Sound changed')); } else if (r !== 'done') navigation.navigate('PlayerSettings'); return; }
    const url = Platform.OS === 'ios' ? (a.ios ?? a.url) : (a.android ?? a.url);
    if (url) { Linking.openURL(url).catch(() => setErr($t('app.screens.RjiAi.app_not_installed', 'That app isn’t on this phone, or it can’t open this link.'))); return; }
    if (a.route) { const [r, p] = a.route.split(':'); openRoute(r, (a as any).params ?? (p ? { slug: p } : undefined)); }
  };
  useEffect(() => () => { Speech.stop(); }, []);
  // "Hello RAJI": only with the admin's switch, the person's own opt-in and microphone switch, the app in front and the battery not low (lib/rjiWake).
  const [wakeWords, setWakeWords] = useState<string[]>(['hello raji', 'hey raji', 'ok raji', 'hello rji', 'hey rji', 'ok rji']); const wakeOpt = st?.settings?.wakeWord === true;
  useEffect(() => { if (on && wakeOpt) call<{ wakeWords: string[] }>('GET', '/rji/phone/capabilities').then(r => { if (r.wakeWords?.length) setWakeWords(r.wakeWords); }).catch(() => {}); }, [on, wakeOpt]);
  const wake = useWakeWord({ optedIn: on && wakeOpt, micOn: st?.settings?.switches?.microphone === true, words: wakeWords, lang: st?.settings?.lang ?? 'en-IN', onWake: said => { if (said) send(said); else show($t('app.screens.RjiAi.yes_say_what_you_need', 'Yes? Say what you need after “Hello RAJI”.')); } });
  // Chat can be off while RAJI is on: settings (and the stop button) must still be reachable.
  // Chat off but RAJI 1.0 on (how production runs): this page is RAJI 1.0 itself, so RAJI never opens on a closed door.
  if (rjiOn && !here) return <WebOff navigation={navigation} />;
  if (rjiOn && !on && raji01) return <RajiAsk navigation={navigation} route={route} />;
  if (!on) return <Screen><Header title={$t("app.screens.RjiAi.rji_ai", "RAJI")} /><Text style={T.small}>{rjiOn ? $t('app.screens.RjiAi.chat_off', 'RAJI chat is off right now. Your settings still work.') : $t('app.screens.RjiAi.off', 'RAJI is not available right now.')}</Text>
    {rjiOn ? <Btn title={$t('app.screens.RjiAi.open_settings', 'RAJI settings')} onPress={() => navigation.navigate('RjiSettings')} /> : null}</Screen>;
  const tier = st?.tier ?? 'free'; const chat = st?.features?.chat;
  const micShown = voiceOn && st?.settings?.switches?.voice !== false; const mic = async () => { if (rec.on) { rec.stop(true); return; }
    if (st?.settings?.switches?.microphone === false) {      // one question here instead of a trip to the settings
      if (!(await confirm({ title: $t('app.screens.RjiAi.mic_ask', 'Let RAJI listen?'), message: $t('app.screens.RjiAi.mic_ask_sub', 'RAJI listens when you tap Speak. You can switch it off again in RAJI settings.'), ok: $t('app.screens.RjiAi.mic_yes', 'Yes'), cancel: $t('app.screens.RjiAi.mic_no', 'Not now') }))) return;
      try { const s = await turnOn(call, 'microphone'); setSt(x => (x ? { ...x, settings: s } : x)); } catch (e: any) { setErr(e?.message ?? $t('app.screens.RjiAi.fb7', 'Not saved')); return; } }
    rec.start(); };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={isDefault(as, 'name') ? $t("app.screens.RjiAi.rji_ai", "RAJI") : as.name} sub={isDefault(as, 'line') ? $t('app.screens.RjiAi.sub', 'Your personal agent, 24/7 · automated · never shares passwords, OTPs or card numbers') : `${as.line} · ${$t('app.screens.RjiAi.sub_safe', 'automated · never shares passwords, OTPs or card numbers')}`}
      right={<Chip label={tier[0].toUpperCase() + tier.slice(1)} active color={k.accent} onPress={plans ? () => navigation.navigate('RjiPlans') : undefined} />} />
    <RajiFestLine />
    {wake === 'listening' ? <Tag label={$t('app.screens.RjiAi.wake_listening', 'Listening for “Hello RAJI” on this phone')} color={k.accent} bg={k.surface} /> : wake === 'unavailable' ? <Text style={[T.small, { color: k.soft }]}>{$t('app.screens.RjiAi.wake_unavailable', 'This phone cannot listen for “Hello RAJI” on its own. Use the Speak button.')}</Text> : null}
    {st?.stopped ? <Tag label={$t("app.screens.RjiAi.paused_by_vibeloop", "Paused by LoopVib")} color={C.pink} bg={C.dangerSoft} /> : null}
    {st?.ownAiOff ? <Card><Text style={T.small}>{$t('app.screens.RjiAi.own_is_off', 'RAJI is switched off for you.')}</Text>
      <Btn small title={$t('app.screens.RjiAi.own_on', 'Turn RAJI on')} style={{ marginTop: 8 }} onPress={() => turnOn(call, 'all').then(loadSt).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb7', 'Not saved')))} /></Card> : null}
    {!lines.length && !st?.stopped ? <RajiHero title={$t('app.raji.c.hi', "Hi, I'm RAJI")} sub={$t('app.raji.c.sub', 'Ask me anything, or let me do it for you.')} onAsk={q => send(q)} /> : null}
    {lines.map((l, i) => <View key={i} style={{ alignSelf: l.from === 'user' ? 'flex-end' : 'flex-start', maxWidth: '86%', marginBottom: 8 }}>
      <View style={[{ backgroundColor: l.from === 'user' ? k.accent : k.surface, borderRadius: k.radius, padding: vsp(12) }, loop && (l.from === 'user' ? { borderRadius: 24, borderBottomRightRadius: 8, paddingHorizontal: vsp(18), paddingVertical: vsp(10) } : { backgroundColor: 'transparent', padding: 0 })]}>
        <Text style={[{ color: l.from === 'user' ? inkOn(k.accent) : k.ink, fontSize: T.body.fontSize, lineHeight: 22 }, loop && { fontSize: vfs(18), lineHeight: 26, fontWeight: '600' }]}>{l.text}</Text>
        {l.from === 'rji' ? <Text style={{ color: k.soft, fontSize: vfs(11), marginTop: 4 }}>{l.label}</Text> : null}
        {l.from === 'rji' ? <RajiSources items={l.sources} agree={l.agree} unsourced={l.unsourced} /> : null}{l.from === 'rji' ? <AnswerMarks l={l} ink={k.ink} soft={k.soft} /> : null}
        {l.actions?.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 8 }}>{l.actions.filter(a => !a.topic || i === lines.length - 1).map(a => <Chip key={a.topic ?? a.route ?? a.url ?? a.label} label={a.label} color={k.accent} onPress={() => openAction(a)} />)}</View> : null}
        {l.topic?.picked && l.topic.key && !temp && lines[i - 1]?.from === 'user' ? <View style={{ marginTop: 6 }}><KeepLine text={lines[i - 1].text} topic={l.topic.key} color={k.soft} /></View> : null}
      </View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 4, marginTop: 4, justifyContent: l.from === 'user' ? 'flex-end' : 'flex-start' }}>
        {l.from === 'rji' ? <><Chip label={$t('app.screens.RjiAi.copy', 'Copy')} onPress={() => copy(l.text)} /><Chip label={$t('app.screens.RjiAi.share', 'Share')} onPress={() => { Share.share({ message: `${l.text}\n\n${l.label ?? 'RAJI'}` }).catch(() => {}); }} />{saveOn ? (['pdf', 'xlsx'] as const).map(x => <Chip key={x} label={x === 'pdf' ? $t('app.screens.RjiAi.save_pdf', 'Save as PDF') : $t('app.screens.RjiAi.save_xlsx', 'Save as Excel')} onPress={() => saveAs(i, x)} />) : null}</> : null}
        {!busy && i === lines.length - 1 && lastAsk(lines) >= 0 ? <Chip label={$t('app.screens.RjiAi.again', 'Try again')} onPress={() => send(lines[lastAsk(lines)].text, undefined, true)} /> : null}
        {!busy && l.from === 'user' && i === lastAsk(lines) ? <Chip label={$t('app.screens.RjiAi.edit', 'Edit')} active={editing} color={k.accent} onPress={() => { setEditing(!editing); setTxt(editing ? '' : l.text); }} /> : null}</View></View>)}
    {busy ? <RajiWait color={k.soft} /> : null}
    {heardUrl ? <AudioPlayer url={heardUrl} title={$t("app.screens.RjiAi.rji_ai", "RAJI")} start /> : null}
    {err ? <View style={{ marginBottom: 8 }}><Text accessibilityRole="alert" style={[T.small, { color: C.pink }]}>{err}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>{!busy && voiceAgain.current ? <Chip label={$t('app.screens.RjiAi.voice_again', 'Send the recording again')} color={k.accent} onPress={() => { const f = voiceAgain.current; if (f) void voiceTurn(f); }} /> : null}
        <Chip label={$t('app.screens.RjiAi.person', 'Get help from a person')} onPress={() => navigation.navigate('ContactSupport', { subject: (lines[lastAsk(lines)]?.text ?? '').slice(0, 120) })} /></View></View> : null}
    {rec.on ? <Text style={[T.small, { color: k.accent }]}>{$t('app.screens.RjiAi.listening', 'Listening… tap the mic again to send. Nothing is kept unless you turned transcripts on.')}</Text> : null}
    {temp ? <Tag label={$t('app.screens.RjiAi.temp_on', 'Temporary chat: not saved, and RAJI’s memory is not used')} color={k.accent} bg={k.surface} /> : null}
    {editing ? <Text style={[T.small, { color: k.accent }]}>{$t('app.screens.RjiAi.editing', 'Changing your last question. The old answer is replaced.')}</Text> : null}
    <AskHelp text={txt} busy={busy} memory={!temp} navigation={navigation} onParts={q => { rest.current = q.slice(1); send(q[0]); }} />
    <TourSpot id="raji.ask">
    {compact ? <FieldRow bar style={{ gap: 8, padding: 4, paddingLeft: 4, borderRadius: 26, backgroundColor: k.surface, borderWidth: 1, borderColor: C.line }}>
      <View style={{ flex: 1 }}><Field placeholder={$t('app.screens.RjiAi.ask', 'Ask RAJI')} value={txt} onChangeText={setTxt} onSubmitEditing={() => send()} returnKeyType="send" /></View>
      {micShown ? <Btn iconOnly icon="mic" title={rec.on ? $t('app.screens.RjiAi.stop', 'Send') : $t('app.screens.RjiAi.speak', 'Speak')} kind={rec.on ? 'danger' : 'ghost'} small disabled={busy} onPress={mic} /> : null}
      {busy ? <Btn iconOnly icon="close" title={$t('app.screens.RjiAi.stop_answer', 'Stop')} kind="danger" small onPress={stop} /> : <Btn iconOnly icon="send" title={$t('app.screens.RjiAi.send', 'Send')} small disabled={!txt.trim()} onPress={() => send()} />}
    </FieldRow> : <>    <Field placeholder={$t('app.screens.RjiAi.ask', 'Ask RAJI')} value={txt} onChangeText={setTxt} onSubmitEditing={() => send()} returnKeyType="send" />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>{busy ? <Btn title={$t('app.screens.RjiAi.stop_answer', 'Stop')} kind="danger" onPress={stop} small style={{ flex: 1 }} /> : <Btn title={$t('app.screens.RjiAi.send', 'Send')} onPress={() => send()} disabled={!txt.trim()} small style={{ flex: 1 }} />}
      {voiceOn && st?.settings?.switches?.voice !== false ? <Btn icon="mic" title={rec.on ? $t('app.screens.RjiAi.stop', 'Send') : $t('app.screens.RjiAi.speak', 'Speak')} kind={rec.on ? 'danger' : 'ghost'} small disabled={busy}
        onPress={mic} /> : null}
      <Btn title={$t('app.screens.RjiAi.settings', 'Settings')} kind="ghost" small onPress={() => navigation.navigate('RjiSettings')} /></View>
    </>}
    </TourSpot>
    {chat ? <Text style={[T.small, { color: k.soft, marginBottom: 6 }]}>{typeof chat.value === 'number' ? $t('app.screens.RjiAi.used_today', '{n} of {m} messages today').replace('{n}', String(chat.used)).replace('{m}', String(chat.value)) : ''}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{lines.length || temp ? <Chip label={$t('app.screens.RjiAi.new_chat', 'New chat')} color={k.accent} onPress={() => askNew(false)} /> : null}
      {talk && !busy ? <Chip label={$t('app.screens.RajiTalk.title', 'Talk to RAJI')} color={k.accent} onPress={() => navigation.navigate('RajiTalk')} /> : null}
      {!temp ? <Chip label={$t('app.screens.RjiAi.temp_start', 'Temporary chat')} onPress={() => askNew(true)} /> : null}{compact ? <Chip label={$t('app.screens.RjiAi.settings', 'Settings')} onPress={() => navigation.navigate('RjiSettings')} /> : null}</View>
    <Care />
    <View style={{ height: 8 }} />
    {lines.length === 0 ? <Card><Text style={[T.body, { color: k.ink }]}>{$t('app.screens.RjiAi.hello', 'Hi, I am RAJI. I can set reminders, remember things for you, find help, and chat. Anything that sends, posts or pays waits for your OK.')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 10 }}>{raji01 && why ? <Chip label={$t('app.screens.RajiAsk.why_notif', 'Why did I get that notification?')} color={k.accent} onPress={() => send($t('app.screens.RajiAsk.why_notif', 'Why did I get that notification?'), why)} /> : null}
        {[...starters($t), ...(raji01 ? STARTERS : [])].map(q => <Chip key={q} label={q} color={k.accent} onPress={() => send(q)} />)}</View></Card> : null}
    {lines.length === 0 ? <PromoSlot placement="raji" /> : null}
    <BriefCard navigation={navigation} />
    {bizOn && !simple ? <Card onPress={() => navigation.navigate('RajiBusiness')}><Row icon="spark" title={$t('app.screens.RajiBusiness.title', 'RAJI for business')} sub={$t('app.screens.RajiBusiness.open_sub', 'Descriptions, reply drafts and tools for your shop')} /></Card> : null}
  </Screen>{toast}</View>;
}

/** The texts of the "RAJI is listening" notice, and where "Hello RAJI" opens. */
export const alwaysText = (nav: { navigate: (r: string) => void }) => ({ title: $t('app.screens.RjiSettings.listening', 'RAJI is listening'), body: $t('app.screens.RjiSettings.listeningsub', 'Say “Hello RAJI”. Only these words are heard.'), stop: $t('app.screens.RjiSettings.stop_now', 'Stop'), onWake: () => nav.navigate('RajiAsk') });

/** The person's own switch for RAJI 1.0 questions. It was on the RAJI 1.0 page; the RAJI home has no room for it. */
function AskSwitch() {
  const on = useConfig(x => (x.cfg.features as any).raji01 === true); const [mine, setMine] = useState<boolean | null>(null);
  useEffect(() => { if (on) call<{ on: boolean; mine?: boolean }>('GET', '/raji/status').then(r => setMine(r.on ? r.mine !== false : null)).catch(() => {}); }, [on]);
  if (!on || mine === null) return null;
  return <Card><ToggleRow label={$t('app.screens.RjiSettings.questions', 'Answer my questions about LoopVib, places and trips')} value={mine} onChange={v => { setMine(v); call('PUT', '/raji/me', { on: v }).catch(() => setMine(!v)); }} /></Card>;
}

export function RjiSettings({ navigation, route }: any) {
  const feats = useConfig(x => x.cfg.features as any); const f = (key: string) => feats[key] === true;      // a part that is OFF has no row here
  const [tab, setTab] = useState<string>(['voice', 'language', 'approvals'].includes(route?.params?.tab) ? route.params.tab : 'main'); const [before, setBefore] = useState<Settings | null>(null); const webAdmin = useConfig(x => (x.cfg as any).rajiWeb?.admin === true);
  const adsOn = useConfig(x => sectionOn('Business', x.cfg.features as any));      // Ads Manager off: no ad help either
  const on = useConfig(x => (x.cfg.features as any).rji === true); const k = useSky(); const { toast, show } = useToast(); const wakeAdmin = useConfig(x => (x.cfg.features as any).rjiWakeWord === true); const callVoiceAdmin = useConfig(x => (x.cfg.features as any).rjiCallVoice === true); const allDay = useConfig(x => (x.cfg.features as any).rjiVoice247 === true);
  const [always, setAlways] = React.useState<any>(null); const [setup, setSetup] = React.useState<'idle' | 'busy' | 'ready' | 'nonet' | 'off'>('idle');
  React.useEffect(() => { if (allDay && Platform.OS === 'android') call('GET', '/rji/voice/capabilities').then(c => setAlways(c?.always ?? null)).catch(() => {}); }, [allDay, setup]);
  const [s, setS] = useState<Settings | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = () => call<Settings>('GET', '/rji/settings').then(setS).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb6', 'Could not load')));
  useEffect(() => { if (on) load(); }, [on]);
  if (!on) return <Screen><Header title={$t("app.screens.RjiAi.rji_ai_settings", "RAJI Settings")} /><OffNote text={$t('app.screens.RjiAi.off', 'RAJI is not available right now.')} of={['rji']} /></Screen>;
  // What was tapped shows at once; when the server says no, its own answer is shown again.
  const save = (body: Partial<Settings> & { switches?: Record<string, boolean> }) => { setBusy(true); setS(x => (x ? { ...x, ...body, switches: { ...x.switches, ...(body.switches ?? {}) } } : x));
    return call<Settings>('PUT', '/rji/settings', body).then(setS).catch(e => { setErr(e?.message ?? $t('app.screens.RjiAi.fb7', 'Not saved')); return call<Settings>('GET', '/rji/settings').then(setS).catch(() => {}); }).finally(() => setBusy(false)); };
  const pause = (onP: boolean) => call('POST', '/rji/pause', { on: onP }).then(() => setS(x => x ? { ...x, paused: onP } : x)).catch(e => setErr(e?.message));
  // Everything stops at once, without a question. The switches as they were stay one tap away while this page is open.
  const stopAll = () => { const was = s; setBusy(true); return call<any>('POST', '/rji/stop').then(() => { setBefore(was); show($t('app.screens.RjiAi.stopped_chat_stays_on', 'Stopped. Chat stays on.')); return call<Settings>('GET', '/rji/settings').then(setS); }).catch(e => setErr(e?.message)).finally(() => setBusy(false)); };
  const putBack = () => { const was = before; if (!was || busy) return; setBusy(true); call<Settings>('PUT', '/rji/settings', { switches: was.switches }).then(r => (was.paused ? r : call('POST', '/rji/pause', { on: false }).then(() => ({ ...r, paused: false }))))
    .then(r => { setS(r); setBefore(null); show($t('app.screens.RjiSettings.put_back_done', 'Your switches are back')); }).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb7', 'Not saved'))).finally(() => setBusy(false)); };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.RjiAi.rji_ai_settings", "RAJI Settings")} sub={$t('app.screens.RjiSettings.sub', 'You control everything here. The admin can limit, never force a switch on for you.')} />
    <LoadState loading={!s && !err} err={err} onRetry={() => { setErr(null); load(); }} />
    {s ? <>
      <View accessibilityRole="tablist" style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: 10 }}>{tabs($t).map(([id, name]) => <Chip key={id} label={name} active={tab === id} color={k.accent} onPress={() => setTab(id)} />)}</View>
      {tab === 'main' ? <><PlanCard navigation={navigation} /><PhoneModelCard /><AskSwitch />
        {webAdmin ? <Card><ToggleRow label={$t('app.screens.RjiSettings.web', 'RAJI on the web app')} value={s.switches.web !== false} onChange={v => save({ switches: { web: v } }).then(() => { loadConfig().catch(() => {}); })} /></Card> : null}</> : null}
      {tab === 'approvals' ? <Card><Text style={[T.tiny, { color: k.soft }]}>{$t("app.screens.RjiAi.approval_mode", "APPROVAL MODE")}</Text><View accessibilityRole="radiogroup" style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6, marginBottom: 8 }}>{approvals($t).map(m => <Chip key={m.id} label={m.name} active={s.approval === m.id} color={k.accent} onPress={() => save({ approval: m.id as Approval })} />)}</View>
        <Text style={[T.body, { color: k.ink }]} accessibilityLiveRegion="polite">{approvals($t).find(m => m.id === s.approval)?.line}</Text>
        <Text style={[T.small, { marginTop: 6, color: k.soft }]}>{$t('app.screens.RjiSettings.highrisk', 'Money, security and deletions always ask, whatever you choose.')}</Text></Card> : null}
      {tab === 'language' ? <Card><Head soft={k.soft}>{$t('app.screens.RjiSettings.lang', 'MY LANGUAGE')}</Head>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6, marginBottom: 8 }}>{RAJI_LANGS.map(([code, name]) => <Chip key={code} label={name} active={s.lang === code} color={k.accent} onPress={() => save({ lang: code })} />)}</View>
        <ToggleRow label={$t('app.screens.RjiSettings.autodetect', 'Reply in the language I speak or write (Hinglish too)')} value={s.autoDetect !== false} onChange={v => save({ autoDetect: v })} /></Card> : null}
      {tab === 'voice' ? <Card>
        {hushShown() ? <Field label={$t('app.screens.RjiSettings.away', 'What RAJI says when I miss a call (Call assistance on, Pro+)')} value={s.awayText ?? ''} onChangeText={v => setS({ ...s, awayText: v })} onEndEditing={() => save({ awayText: s.awayText ?? '' })} placeholder={$t('app.screens.RjiSettings.awayph', 'Empty: a default in the caller\'s language')} /> : null}
        <ToggleRow label={$t('app.screens.RjiSettings.transcripts', 'Keep transcripts of my voice chats')} value={s.saveVoiceTranscripts === true} onChange={v => save({ saveVoiceTranscripts: v })} />
        {wakeAdmin ? <><ToggleRow label={$t('app.screens.RjiSettings.wake', 'Listen for “Hello RAJI” while RAJI is open')} value={s.wakeWord === true} onChange={v => save({ wakeWord: v })} />
          <Text style={[T.small, { color: k.soft }]}>{$t('app.screens.RjiSettings.wakesub', 'On this phone only. A listening sign shows. It stops on low battery and when you leave the app.')}</Text></> : null}
        {wakeAdmin && allDay && Platform.OS === 'android' ? <><ToggleRow label={$t('app.screens.RjiSettings.allday', 'Listen for “Hello RAJI” all day')} value={(s as any).voice247 === true} onChange={v => save({ voice247: v } as any).then(() => syncAlways(alwaysText(navigation)))} />
          <Text style={[T.small, { color: k.soft }]}>{$t('app.screens.RjiSettings.alldaysub', 'A “RAJI is listening” notice stays on while it is on. Only “Hello RAJI” is heard; nothing is kept. It stops on low battery.')}</Text></> : null}
        {wakeAdmin && allDay && Platform.OS === 'android' && (s as any).voice247 === true && always && always.fetch?.userButton && !modelReady(always.model) ? <Btn small kind="ghost" title={setup === 'busy' ? $t('app.screens.RjiSettings.settingup', 'Setting up…') : $t('app.screens.RjiSettings.setupnow', 'Set up voice on this phone now')} onPress={() => { if (setup === 'busy') return; setSetup('busy'); setupNow(alwaysText(navigation)).then(r => { setSetup(r); show(r === 'ready' ? $t('app.screens.RjiSettings.setupdone', 'RAJI is ready to hear “Hello RAJI”.') : r === 'nonet' ? $t('app.screens.RjiSettings.setupnonet', 'Not now: connect to Wi-Fi and try again.') : $t('app.screens.RjiSettings.setupoff', 'Not available yet.')); }); }} /> : null}
        {callVoiceAdmin ? <><ToggleRow label={$t('app.screens.RjiSettings.callvoice', 'Let RAJI speak in my calls when I ask')} value={(s as any).callVoice === true} onChange={v => save({ callVoice: v } as any)} />
          <Text style={[T.small, { color: k.soft }]}>{$t('app.screens.RjiSettings.callvoicesub', 'RAJI first tells the other person that an automated assistant is speaking. RAJI never records calls.')}</Text></> : null}
        <Text style={[T.small, { color: k.soft }]}>{$t('app.screens.RjiSettings.voicenote', 'When this is off, voice chats are answered and then forgotten.')}</Text></Card> : null}
      {tab !== 'approvals' ? null : mayGroups($t, f, { ads: adsOn, calls: hushShown() }).map(g => <Card key={g.id}><Text style={[T.tiny, { color: k.soft, marginBottom: 4 }]}>{g.title.toUpperCase()}</Text>
        {g.rows.map(m => <ToggleRow key={m.keys[0]} label={m.label} value={isOn(m, s.switches)} onChange={v => save({ switches: change(m, v) })} />)}</Card>)}
      {tab === 'main' ? <Card>{f('rjiAutomation') ? <Row title={$t('app.screens.RjiSettings.inbox', 'Inbox and rules')} sub={$t('app.screens.RjiSettings.inboxsub', 'Drafted replies waiting for you; when RAJI may reply')} onPress={() => navigation.navigate('RjiInbox')} /> : null}
        {f('rjiScheduling') ? <Row title={$t('app.screens.RjiSettings.tasks', 'Tasks and reminders')} sub={$t('app.screens.RjiSettings.taskssub', 'At a time you choose')} onPress={() => navigation.navigate('RjiTasks')} /> : null}
        {f('rjiSupport') ? <Row title={$t('app.screens.RjiSettings.support', 'Help by RAJI')} sub={$t('app.screens.RjiSettings.supportsub', 'Ask by text or voice; a ticket to our team when RAJI cannot answer')} onPress={() => navigation.navigate('RjiSupport')} /> : null}
        {f('rjiStudio') ? <Row title={$t('app.screens.RjiSettings.studio', 'RAJI Studio')} sub={$t('app.screens.RjiSettings.studiosub', 'Avatar clips from your photo; your voice sample')} onPress={() => navigation.navigate('RjiStudio')} /> : null}
        {f('rjiShield') ? <Row title={$t('app.screens.RjiSettings.shield', 'RAJI Shield')} sub={$t('app.screens.RjiSettings.shieldsub', 'Scam warnings, caller check, "is this real?"')} onPress={() => navigation.navigate('RjiShield')} /> : null}
        {(f('rjiAssist') || f('rjiTranslate')) ? <Row title={$t('app.screens.RjiSettings.write', 'Writing help')} sub={$t('app.screens.RjiSettings.writesub', 'Summary, reply, polish, tone, reminders from text you paste')} onPress={() => navigation.navigate('RjiWrite')} /> : null}
        {adsOn && f('rjiAds') ? <Row title={$t('app.screens.RjiSettings.ads', 'Advertising assistant')} sub={$t('app.screens.RjiSettings.adssub', 'Draft campaigns, read verified ad numbers')} onPress={() => navigation.navigate('RjiAds')} /> : null}
        {f('rjiIntegrations') ? <Row title={$t('app.screens.RjiSettings.apps', 'Connected apps')} sub={$t('app.screens.RjiSettings.appssub', 'LoopVib messages and comments; others when available')} onPress={() => navigation.navigate('RjiIntegrations')} /> : null}
        <RjiCreateEntry navigation={navigation} />
        <RjiOutreachEntry navigation={navigation} /><RajiCrewEntry navigation={navigation} /><RjiMoreEntries navigation={navigation} />
        <RjiLeadsCard /><RajiLifeEntry navigation={navigation} />
        <RjiPlansRow navigation={navigation} />
        <Row title={$t("app.screens.RjiAi.memory_and_data", "Memory and data")} sub={$t('app.screens.RjiSettings.memory', 'See, delete, export')} onPress={() => navigation.navigate('RjiPanel')} /></Card> : null}
      <RajiLinesLeft k={k} />
      <Btn title={$t('app.screens.RjiSettings.stop', 'Stop all RAJI activity')} kind="danger" onPress={stopAll} disabled={busy} />
      {before ? <Btn title={$t('app.screens.RjiSettings.put_back', 'Turn my switches back on')} kind="ghost" onPress={putBack} disabled={busy} style={{ marginTop: 8 }} /> : null}
      <View style={{ height: 8 }} /><Btn title={s.paused ? $t('app.screens.RjiSettings.resume', 'Resume automations') : $t('app.screens.RjiSettings.pause', 'Pause all automations')} kind="ghost" onPress={() => pause(!s.paused)} disabled={busy} />
    </> : null}
  </Screen>{toast}</View>;
}

export function RjiPlans({ navigation }: any) {
  const on = useConfig(x => (x.cfg.features as any).rji === true); const k = useSky(), shown = usePayShown('rji'); const { toast, show } = useToast();
  const [p, setP] = useState<Plans | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = () => call<Plans>('GET', '/rji/plans').then(setP).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb8', 'Could not load')));
  useEffect(() => { if (on) load(); }, [on]);
  if (!on) return <Screen><Header title={$t("app.screens.RjiAi.rji_ai_plans", "RAJI plans")} /><OffNote text={$t('app.screens.RjiAi.off', 'RAJI is not available right now.')} of={['rji']} /></Screen>;
  const trial = (tier: string) => { setBusy(true); call('POST', '/rji/trial', { tier }).then(() => { show($t('app.screens.RjiAi.trial_started', 'Trial started')); return load(); }).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb9', 'No trial'))).finally(() => setBusy(false)); };
  const buy = (tier: string, period: 'month' | 'quarter' | 'year') => { setBusy(true); call<any>('POST', '/rji/subscribe', { tier, period }).then(o => { if (o?.payUrl) { Linking.openURL(o.payUrl).catch(() => show($t('app.screens.RjiAi.payment_page_not_opened', 'The payment page didn’t open. Please try again.'))); if (o.orderId) openPaymentResult(o.orderId); } else show($t('app.screens.RjiAi.payment_page_not_yet', 'Paying isn’t open yet.')); }).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb10', 'Not available'))).finally(() => setBusy(false)); };
  const cancel = () => call<any>('POST', '/rji/cancel').then(r => { show(r.message); return load(); }).catch(e => setErr(e?.message));
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.RjiAi.rji_ai_plans", "RAJI plans")} sub={p ? `${p.mine.name}${p.mine.paid ? ` · ${$t('app.screens.RjiPlans.until', 'until {day}').replace('{day}', date(p.mine.paid.endsAt, { day: 'numeric', month: 'short', year: 'numeric' }))}` : ''}` : ''} />
    <LoadState loading={!p && !err} err={err} onRetry={() => { setErr(null); load(); }} />
    {p ? <>
      <PlayPlans kind="rji" changed={load} />
      {p.needsPlan && shown ? <Card><Text style={[T.small, { color: k.ink }]}>{$t('app.screens.RjiPlans.needs', 'Choose a plan to use RAJI. You are charged only when you pay, and nothing renews by itself.')}</Text></Card> : null}
      {p.tiers.filter(t => shown || t.tier === p.mine.tier).map(t => { const mine = t.tier === p.mine.tier; return <Card key={t.tier} style={mine ? { borderColor: k.accent, borderWidth: 1 } : undefined}>
        <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}><View style={{ flex: 1 }}><Text style={[T.h3, { color: k.ink }]}>{t.name} {mine && !p.needsPlan ? <Text style={{ color: k.accent, fontSize: vfs(12) }}>· {$t('app.screens.RjiPlans.yours', 'yours')}</Text> : null}</Text><Text style={[T.small, { color: k.soft }]}>{t.blurb}</Text></View>
          {!shown || (t.month && (!mine || p.needsPlan)) ? null : <Text style={[T.h3, { color: k.ink, marginLeft: 12, flexShrink: 0 }]}>{t.month ? `${rupees(t.month)} ${$t('app.screens.RjiPlans.a_month', 'a month')}` : t.tier === 'free' ? '₹0' : $t('app.screens.RjiPlans.ask_us', 'Ask us')}</Text>}</View>
        {planWords(t.features).map(w => <Text key={w} style={[T.small, { color: k.soft, marginTop: 4 }]}>{w}</Text>)}
        {shown && t.month && (!mine || p.needsPlan) ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 10 }}>{t.trialDays ? <Btn title={$t('app.screens.RjiPlans.try_days', 'Try it {n} days').replace('{n}', String(t.trialDays))} kind="ghost" small onPress={() => trial(t.tier)} disabled={busy} /> : null}
          <Btn title={`${payTitle(rupees(t.month))} ${$t('app.screens.RjiPlans.a_month', 'a month')}`} small onPress={() => buy(t.tier, 'month')} disabled={busy} />{t.quarter ? <Btn title={`${payTitle(rupees(t.quarter))} ${$t('app.screens.RjiPlans.a_quarter', 'for 3 months')}`} kind="ghost" small onPress={() => buy(t.tier, 'quarter')} disabled={busy} /> : null}{t.year ? <Btn title={`${payTitle(rupees(t.year))} ${$t('app.screens.RjiPlans.a_year', 'a year')}`} kind="ghost" small onPress={() => buy(t.tier, 'year')} disabled={busy} /> : null}</View> : null}
        {shown && t.year && (!mine || p.needsPlan) ? <PartsOffer kind="rji" amount={t.year} path="/rji/subscribe" body={{ tier: t.tier, period: 'year' }} show={show} /> : null}
      </Card>; })}
      {shown ? <Text style={[T.small, { color: k.soft }]}>{p.note}</Text> : null}
      {p.mine.paid && p.mine.paid.source !== 'admin' && (p.mine as { via?: string }).via !== 'play' ? <Btn title={$t('app.screens.RjiPlans.cancel', 'Cancel my plan at its end date')} kind="ghost" onPress={cancel} /> : null}
      {p.mine.bundled ? <Text style={[T.small, { color: k.soft }]}>{$t('app.screens.RjiPlans.bundled', 'Included in your LoopVib plan: ')}{p.mine.bundled}</Text> : null}
    </> : null}
  </Screen>{toast}</View>;
}

// ---------------------------------------------------------------- phase 3: inbox, rules, tasks, integrations (R192)
type InboxItem = { title?: string; canEdit?: boolean; where?: string; costPaise?: number; endsAt?: number; fp?: string; id: string; kind: 'dm' | 'comment' | 'lead' | 'ask'; convId?: string; from?: string; heard: string; draft: string; lang?: string; mode: string; at: number; status: string };
type Rule = { id: string; kind: 'dm' | 'comment' | 'lead'; mode: 'suggest' | 'approve' | 'auto'; when: 'always' | 'away' | 'keywords'; keywords: string[]; text: string; on: boolean ; then?: 'reply' | 'remind' | 'notify'; inMin?: number };
type RuleRun = { rule: string; kind: Rule['kind']; from: string | null; did: 'draft' | 'sent' | 'reminder' | 'notice' | 'full'; at: number };
const ruleKind = (x: Rule['kind']) => x === 'dm' ? $t('app.screens.RjiRules.k_dm', 'Messages') : x === 'comment' ? $t('app.screens.RjiRules.k_comment', 'Comments') : $t('app.screens.RjiRules.k_lead', 'New leads');
const ruleKindOne = (x: InboxItem['kind']) => x === 'dm' ? $t('app.screens.RjiInbox.k_dm', 'Message') : x === 'comment' ? $t('app.screens.RjiInbox.k_comment', 'Comment') : $t('app.screens.RjiInbox.k_lead', 'New lead');
const ruleThen = (x: 'reply' | 'remind' | 'notify') => x === 'reply' ? $t('app.screens.RjiRules.t_reply', 'Write a reply') : x === 'remind' ? $t('app.screens.RjiRules.t_remind', 'Remind me') : $t('app.screens.RjiRules.t_notify', 'Tell me');
const ruleDid = (x: RuleRun['did']) => x === 'sent' ? $t('app.screens.RjiRules.d_sent', 'Sent') : x === 'draft' ? $t('app.screens.RjiRules.d_draft', 'Waiting in your inbox') : x === 'reminder' ? $t('app.screens.RjiRules.d_reminder', 'Reminder set') : x === 'notice' ? $t('app.screens.RjiRules.d_notice', 'Told you') : $t('app.screens.RjiRules.d_full', 'Not set: your plan’s reminders are full or switched off');
type Task = { id: string; action: string; trigger: string; dueAt: number; status: string; payload: { text?: string }; result?: string | null; error?: string | null };
type Integration = { id: string; name: string; status: 'connected' | 'off' | 'unavailable'; features: string[]; permissions: string[]; error?: string | null; canDisconnect: boolean };
const when = (ms: number) => dateTime(ms, { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });

// Small read-only cards: each asks its own route and shows nothing when the part is off (404) or fails.
type Brief = { line: string; inboxWaiting: number; tasksDueToday: number; tasksOverdue: number; shieldFlags: number };
function BriefCard({ navigation }: any) {
  const on = useConfig(x => (x.cfg.features as any).rjiBrief === true); const k = useSky(); const [b, setB] = useState<Brief | null>(null);
  useEffect(() => { if (on) call<Brief>('GET', '/rji/brief').then(setB).catch(() => {}); }, [on]);
  if (!on || !b) return null;
  return <Card><Text style={[T.tiny, { color: k.soft }]}>{$t('app.screens.RjiAi.brief', 'TODAY')}</Text><Text style={[T.body, { color: k.ink, marginTop: 4 }]}>{b.line}</Text>
    <TourSpot id="raji.tasks">
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 8 }}>
      <Chip label={b.inboxWaiting ? $t('app.screens.RjiAi.n_waiting', 'Waiting for your yes: {n}').replace('{n}', String(b.inboxWaiting)) : $t('app.screens.RjiAi.rji_ai_inbox', 'RAJI Inbox')} color={k.accent} onPress={() => navigation.navigate('RjiInbox')} />
      <Chip label={b.tasksOverdue ? $t('app.screens.RjiAi.n_late', 'Late: {n}').replace('{n}', String(b.tasksOverdue)) : b.tasksDueToday ? $t('app.screens.RjiAi.n_today', 'Today: {n}').replace('{n}', String(b.tasksDueToday)) : $t('app.screens.RjiAi.rji_ai_tasks', 'RAJI Tasks')} color={k.accent} onPress={() => navigation.navigate('RjiTasks')} />
      <Chip label={b.shieldFlags ? $t('app.screens.RjiAi.n_flags', 'Scam warnings: {n}').replace('{n}', String(b.shieldFlags)) : $t('app.screens.RjiAi.rji_shield', 'RAJI Shield')} color={k.accent} onPress={() => navigation.navigate('RjiShield')} /></View></TourSpot></Card>;
}
/** The way to the plans: where they may be bought, or where a plan runs that was paid for (to stop it). */
function RjiPlansRow({ navigation }: any) {
  const shown = usePayShown('rji'), p = useMyRji(!shown); if (!shown && !p?.mine.paid) return null;
  return <Row title={$t("app.screens.RjiAi.plans_and_billing", "Plans and billing")} sub={$t('app.screens.RjiSettings.plans', 'Free, Plus, Pro, Business')} onPress={() => navigation.navigate('RjiPlans')} />;
}
function useMyRji(ask = true) { const [p, setP] = useState<Plans | null>(null); useEffect(() => { if (ask) call<Plans>('GET', '/rji/plans').then(setP).catch(() => {}); }, [ask]); return p; }
/** The person's plan, and nothing about how RAJI works inside (owner, 15 Dec: people see plans and prices only; Free is shown as Free). */
function PlanCard({ navigation }: any) {
  const k = useSky(), p = useMyRji(), shown = usePayShown('rji');
  if (!p) return null;
  return <Card><Head soft={k.soft}>{$t('app.screens.RjiSettings.myplan', 'MY RAJI PLAN')}</Head>
    <Row title={p.mine.name} sub={shown ? $t('app.screens.RjiSettings.seeplans', 'See plans and prices') : undefined} tint={k.accent} onPress={shown || p.mine.paid ? () => navigation.navigate('RjiPlans') : undefined} /></Card>;
}
const OWN_OFF = /(is|are) off in your RAJI settings/i;
/** The person's own switch stops this page: the switch stands right under the words, and the page loads again once it is on. */
function TurnOnHere({ sw, onDone, onErr }: { sw: string; onDone: () => void; onErr: (m: string) => void }) {
  return <Btn small title={$t('app.lib.rajiSwitch.on', 'Turn on')} style={{ marginTop: 8 }} onPress={() => turnOn(call, sw).then(onDone).catch(e => onErr(e?.message ?? $t('app.screens.RjiAi.fb7', 'Not saved')))} />;
}
type MyAccount = { account: { handle: string; name: string; status: string }; plan: { name: string; tier: string }; orders: { id: string; kind: string; amountText: string; status: string; at: number }[]; tickets: { code: string; category: string; status: string; at: number }[]; openTickets: number; sources: string[]; note: string };
function AccountCard() {
  const k = useSky(); const [a, setA] = useState<MyAccount | null>(null); const [err, setErr] = useState<string | null>(null); const [open, setOpen] = useState(false);
  const load = () => { setOpen(true); setErr(null); call<MyAccount>('GET', '/rji/support/account').then(setA).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb11', 'Could not load'))); };
  if (!open) return <Card><Row title={$t('app.screens.RjiSupport.account', 'My account at a glance')} sub={$t('app.screens.RjiSupport.accountsub', 'Plan, payments and tickets. Only your own records.')} onPress={load} /></Card>;
  return <Card><Head soft={k.soft}>{$t('app.screens.RjiSupport.accounthead', 'MY ACCOUNT')}</Head>
    {err ? <Text style={[T.small, { color: C.pink }]}>{err}</Text> : null}
    {err && OWN_OFF.test(err) ? <TurnOnHere sw="accountChecks" onDone={load} onErr={setErr} /> : err ? <Btn small kind="ghost" title={$t('app.screens.RjiAi.again', 'Try again')} style={{ marginTop: 8 }} onPress={load} /> : null}
    {a ? <><Row title={`@${a.account.handle} · ${plainState(a.account.status, $t)}`} sub={`${$t('app.screens.RjiAi.acc_plan', 'RAJI plan')}: ${a.plan.name}`} />
      {a.orders.map(o => <Row key={o.id} title={`${o.amountText} · ${plainState(o.status, $t)}`} sub={`${plainKind(o.kind, $t)} · ${when(o.at)}`} />)}
      {a.tickets.map(t => <Row key={t.code} title={`${$t('app.screens.RjiAi.acc_ticket', 'Ticket')} ${t.code} · ${plainState(t.status, $t)}`} sub={`${plainKind(t.category, $t)} · ${when(t.at)}`} />)}
      <Text style={[T.tiny, { color: k.soft, marginTop: 6 }]}>{$t("app.screens.RjiAi.read_from", "Read from:")} {a.sources.join(', ')}. {a.note}</Text></> : null}</Card>;
}

function PhoneModelCard() {
  const k = useSky(); const { toast, show } = useToast();
  const [m, setM] = useState<RjiLocal.PhoneModel | null>(null); const [st, setSt] = useState<RjiLocal.LocalState>('off'); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null); const [ask, setAsk] = useState(false);
  const load = async () => { const x = await RjiLocal.manifest(); setM(x); setSt(await RjiLocal.localState(x)); };
  useEffect(() => { load(); }, []);
  if (st === 'off' || st === 'no-engine' || !m) return null;
  const get = () => { if (!m) return; setBusy(true); setErr(null); RjiLocal.download(m).then(() => { show($t('app.screens.RjiAi.ready_on_this_phone', 'Ready on this phone')); setAsk(false); }).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb12', 'Not downloaded'))).finally(() => { setBusy(false); load(); }); };
  return <Card><Head soft={k.soft}>{$t('app.screens.RjiSettings.phonemodel', 'RAJI ON THIS PHONE')}</Head>
    <Text style={[T.small, { color: k.ink, marginTop: 4 }]}>{st === 'ready' ? $t('app.screens.RjiSettings.offline_ready', 'RAJI can chat with no internet, and what you ask it then stays on this phone.')
      : `${$t('app.screens.RjiSettings.offline_get', 'Use RAJI with no internet.')} ${m.sizeMb} MB · ${m.minRamGb} GB RAM`}</Text>
    {st === 'not-downloaded' && m && !ask ? <Btn small title={$t('app.screens.RjiSettings.phoneget', 'Download')} style={{ marginTop: 8 }} onPress={() => setAsk(true)} /> : null}
    {st === 'not-downloaded' && m && ask ? <View style={{ marginTop: 8 }}><Text style={[T.small, { color: k.ink }]}>{(m.wifiOnly ? $t('app.screens.RjiSettings.phone_ask_wifi', 'Download about {n} MB over Wi-Fi? You can delete it here any time.') : $t('app.screens.RjiSettings.phone_ask', 'Download about {n} MB? You can delete it here any time.')).replace('{n}', String(m.sizeMb))}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}><Btn small title={busy ? $t('app.screens.RjiSettings.phone_getting', 'Downloading…') : $t('app.screens.RjiSettings.phone_yes', 'Yes, download')} disabled={busy} onPress={get} /><Btn small kind="ghost" title={$t("app.screens.RjiAi.not_now", "Not now")} disabled={busy} onPress={() => setAsk(false)} /></View></View> : null}
    {st === 'ready' ? <Btn small kind="ghost" title={$t('app.screens.RjiSettings.phonedel', 'Delete from this phone')} style={{ marginTop: 8 }} onPress={() => RjiLocal.remove().then(() => { show($t('app.screens.RjiAi.deleted', 'Deleted')); load(); })} /> : null}
    {err ? <Text style={[T.small, { color: C.pink, marginTop: 4 }]}>{err}</Text> : null}{toast}</Card>;
}

type Picked = { id: string; name?: string | null; state?: 'open' | 'hidden' | 'gone' };
export function RjiInbox({ navigation }: any) {
  const on = useConfig(x => (x.cfg.features as any).rji === true); const k = useSky(); const { toast, show } = useToast();
  const [items, setItems] = useState<InboxItem[] | null>(null); const [err, setErr] = useState<string | null>(null); const [edit, setEdit] = useState<Record<string, string>>({}); const [picked, setPicked] = useState<Picked[]>([]); const autoIds = picked.map(x => x.id); const [bound, setBound] = useState(false); const [busy, setBusy] = useState(''); const [again, setAgain] = useState(0);
  const load = () => { call<{ convIds: string[]; chats?: Picked[] }>('GET', '/rji/autochat').then(r => setPicked(r.chats ?? r.convIds.map(id => ({ id })))).catch(() => {}); return call<{ items: InboxItem[]; bound?: boolean }>('GET', '/rji/inbox').then(r => { setItems(r.items); setBound(r.bound === true); setAgain(n => n + 1); }).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb13', 'Could not load'))); };
  useEffect(() => { if (on) load(); }, [on]);
  if (!on) return <Screen><Header title={$t("app.screens.RjiAi.rji_ai_inbox", "RAJI Inbox")} /><OffNote text={$t('app.screens.RjiAi.off', 'RAJI is not available right now.')} of={['rji']} /></Screen>;
  const act = (id: string, m: 'PUT' | 'DELETE', path: string, body: object | undefined, done: string) => { if (busy) return; setBusy(id); setErr(null); call(m, path, body).then(() => show(done)).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb14', 'Not done'))).finally(() => { setBusy(''); load(); }); };
  const pick = (id: string, on: boolean) => act(id, 'PUT', `/rji/autochat/${id}`, { on }, on ? $t('app.screens.RjiInbox.picked', 'RAJI may answer in this chat') : $t('app.screens.RjiInbox.unpicked', 'RAJI asks you first in this chat again'));
  const drop = (it: InboxItem) => { answeredRaji(it.kind, false); return act(it.id, 'DELETE', `/rji/inbox/${it.id}`, undefined, $t('app.screens.RjiInbox.dropped', 'Thrown away')); };
  // The yes goes out with the mark of what is on this screen. When anything changed meanwhile the server does nothing, and the new version is loaded here.
  const yes = (it: InboxItem) => { if (busy) return; setBusy(it.id); setErr(null); const mine = edit[it.id];
    (mine && mine !== it.draft ? call<InboxItem>('PUT', `/rji/inbox/${it.id}`, { draft: mine }) : Promise.resolve(it)).then(now => call<{ status?: string; result?: string }>('POST', `/rji/inbox/${it.id}/send`, yesBody(now)))
      .then(r => { if (it.kind !== 'ask') answeredRaji(it.kind, !mine || mine === it.draft); if (r?.status === 'failed') setErr(r.result || $t('app.screens.RjiInbox.failed', 'That did not work.')); else show(it.kind === 'ask' ? $t('app.components.RajiYes.done', 'Done') : $t('app.screens.RjiRules.d_sent', 'Sent')); })
      .catch(e => { setErr(e?.message ?? $t('app.screens.RjiAi.fb15', 'Not done')); if (bound) setEdit(x => { const { [it.id]: _, ...rest } = x; return rest; }); }).finally(() => { setBusy(''); load(); }); };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.RjiAi.rji_ai_inbox", "RAJI Inbox")} sub={$t('app.screens.RjiInbox.sub', 'Replies RAJI drafted for you. Nothing goes out without your tap.')} right={<Chip label={$t("app.screens.RjiAi.rules", "Rules")} color={k.accent} onPress={() => navigation.navigate('RjiRules')} />} />
    {items ? (() => { const wk = Date.now() - 7 * 86_400_000, waiting = items.filter(x => x.status === 'waiting').length, done = items.filter(x => x.status !== 'waiting' && x.status !== 'failed' && (x.at ?? 0) >= wk);
      return <CHero label={$t('app.raji.c.waiting', 'Waiting for your yes')} value={String(waiting)} kpis={[{ label: $t('app.raji.c.done_week', 'Done this week'), value: String(done.length) }, { label: $t('app.raji.c.replies', 'Replies sent'), value: String(done.filter(x => x.kind !== 'ask').length) }, { label: $t('app.raji.c.asks', 'Tasks done'), value: String(done.filter(x => x.kind === 'ask').length) }]} />; })() : null}{/* the C look (owner 19 Dec): tasks and results from this list only */}
    <TrustStep navigation={navigation} />
    <LoadState loading={!items && !err} err={err} onRetry={() => { setErr(null); load(); }} empty={items && items.length === 0 ? $t('app.screens.RjiInbox.empty', 'Nothing waiting. Drafts appear here when a rule matches a message or comment.') : null} />
    {(items ?? []).map(it => it.kind === 'ask' || it.status !== 'waiting' ? <Card key={it.id}>
      <Head soft={k.soft}>{$t('app.screens.RjiInbox.need_yes', 'YOUR YES IS NEEDED')} · {when(it.at)}</Head>
      <Text style={[T.h3, { color: k.ink, marginTop: 4 }]}>{it.title ?? ''}</Text>
      {it.canEdit && it.status === 'waiting' ? <Field label={$t('app.screens.RjiInbox.words', 'The exact words (you can change them)')} value={edit[it.id] ?? it.draft} onChangeText={v => setEdit(e => ({ ...e, [it.id]: v }))} multiline /> : <Text style={[T.body, { color: k.ink, marginTop: 4 }]}>“{it.draft}”</Text>}
      <AskFacts it={it} ink={k.ink} soft={k.soft} />{it.where ? <HoldDoor id={it.id} waiting={it.status === 'waiting'} /> : null}{it.status === 'waiting' ? <UndoLine it={it} ink={k.ink} soft={k.soft} /> : null}
      {it.status !== 'waiting' ? <AskUnsure it={it} soft={k.soft} done={() => act(it.id, 'DELETE', `/rji/inbox/${it.id}`, undefined, $t('app.components.RajiYes.put_away', 'Put away'))} /> : <View style={{ flexDirection: 'row', gap: 8, marginTop: 12 }}>
        <Btn small title={$t('app.screens.RjiInbox.approve', 'Approve')} style={{ flex: 1 }} disabled={!!busy} onPress={() => yes(it)} />
        <Btn small kind="ghost" title={$t('app.screens.RjiInbox.no', 'No')} disabled={!!busy} onPress={() => drop(it)} /></View>}
    </Card> : <Card key={it.id}>
      <Text style={[T.tiny, { color: k.soft }]}>{[ruleKindOne(it.kind), it.from ?? '', when(it.at)].filter(Boolean).join(' · ')}</Text>
      <Text style={[T.body, { color: k.ink, marginTop: 4 }]}>“{it.heard}”</Text>
      <Field label={$t('app.screens.RjiInbox.draft', 'Reply (edit before sending)')} value={edit[it.id] ?? it.draft} onChangeText={v => setEdit(e => ({ ...e, [it.id]: v }))} multiline />
      <AskFacts it={it} ink={k.ink} soft={k.soft} /><UndoLine it={it} ink={k.ink} soft={k.soft} />
      <View style={{ flexDirection: 'row', gap: 8, marginTop: 8 }}>
        <Btn small title={$t('app.screens.RjiInbox.send', 'Send')} style={{ flex: 1 }} disabled={!!busy} onPress={() => yes(it)} />
        <Btn small kind="ghost" title={$t('app.screens.RjiInbox.throw', 'Throw away')} disabled={!!busy} onPress={() => drop(it)} />
      </View>
      {it.kind === 'dm' && it.convId ? <ToggleRow label={$t('app.screens.RjiInbox.may_answer', 'RAJI may answer by itself in this chat')} value={autoIds.includes(it.convId)} onChange={v => pick(it.convId!, v)} /> : null}</Card>)}
    {picked.length ? <Card><Head soft={k.soft}>{$t('app.screens.RjiInbox.picked_head', 'CHATS WHERE RAJI MAY ANSWER BY ITSELF')}</Head>
      <Text style={[T.small, { color: k.soft, marginTop: 4 }]}>{$t('app.screens.RjiInbox.picked_sub', 'Only where one of your rules says “By itself”. The other person always sees that RAJI wrote it.')}</Text>
      {picked.map(c => <Row key={c.id} title={c.name || (c.state === 'hidden' ? $t('app.screens.RjiInbox.hidden_chat', 'A hidden chat') : $t('app.screens.RjiInbox.gone_chat', 'A chat that is gone'))} right={<Chip label={$t('app.screens.RjiInbox.stop_here', 'Stop')} color={k.accent} onPress={() => pick(c.id, false)} />} />)}</Card> : null}
    {bound ? <Receipts accent={k.accent} soft={k.soft} when={when} again={again} /> : null}
  </Screen>{toast}</View>;
}

export function RjiRules({ navigation }: any) {
  const on = useConfig(x => (x.cfg.features as any).rji === true); const k = useSky(); const { toast, show } = useToast();
  const [items, setItems] = useState<Rule[] | null>(null); const [limit, setLimit] = useState<number | string>(''); const [err, setErr] = useState<string | null>(null); const [runs, setRuns] = useState<RuleRun[]>([]); const leadsOn = useConfig(x => (x.cfg.features as any).rjiLeads === true);
  const [draft, setDraft] = useState<Partial<Rule>>({ kind: 'dm', mode: 'approve', when: 'always', keywords: [], text: '' }); const [kw, setKw] = useState('');
  const load = () => call<{ items: Rule[]; limit: number | string; runs?: RuleRun[] }>('GET', '/rji/rules').then(r => { setItems(r.items); setRuns(r.runs ?? []); setLimit(r.limit); }).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb16', 'Could not load')));
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (on) load(); }, [on]);
  if (!on) return <Screen><Header title={$t("app.screens.RjiAi.rji_ai_rules", "RAJI Rules")} /><OffNote text={$t('app.screens.RjiAi.off', 'RAJI is not available right now.')} of={['rji']} /></Screen>;
  const run = (p: () => Promise<unknown>, done: string, after?: () => void) => { if (busy) return; setBusy(true); setErr(null); p().then(() => { show(done); after?.(); return load(); }).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb17', 'Not saved'))).finally(() => setBusy(false)); };
  const save = (r: Partial<Rule>, after?: () => void) => run(() => call('PUT', '/rji/rules', { ...r, keywords: r.keywords ?? [] }), $t('app.screens.RjiAi.saved', 'Saved'), after);
  const words = kw.split(',').map(x => x.trim()).filter(Boolean);
  const drop = async (r: Rule) => { if (await confirm({ title: $t('app.screens.RjiRules.delete_ask', 'Delete this rule?'), message: ruleWords($t, r), ok: $t('app.screens.RjiRules.delete', 'Delete'), destructive: true })) run(() => call('DELETE', `/rji/rules/${r.id}`), $t('app.screens.RjiAi.deleted', 'Deleted')); };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.RjiAi.rji_ai_rules", "RAJI Rules")} sub={$t('app.screens.RjiRules.sub_short', 'When RAJI may write or send a reply for you.')} right={<Chip label={$t("app.screens.RjiAi.inbox", "Inbox")} color={k.accent} onPress={() => navigation.navigate('RjiInbox')} />} />
    <LoadState loading={!items && !err} err={err} onRetry={() => { setErr(null); load(); }} />
    <Card><Head soft={k.soft}>{$t('app.screens.RjiRules.new', 'NEW RULE')} {typeof limit === 'number' ? `· ${items?.length ?? 0}/${limit}` : ''}</Head>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6, marginBottom: 8 }}>{(['dm', 'comment', ...(leadsOn ? ['lead' as const] : [])] as const).map(x => <Chip key={x} label={ruleKind(x)} active={draft.kind === x} color={k.accent} onPress={() => setDraft(d => ({ ...d, kind: x, ...(x === 'lead' && (d.then ?? 'reply') === 'reply' ? { then: 'notify' as const } : {}), ...(x === 'lead' ? { when: 'always' as const } : {}) }))} />)}</View>
      <Head soft={k.soft}>{$t('app.screens.RjiRules.then', 'WHAT RAJI DOES')}</Head>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6, marginBottom: 8 }}>{(draft.kind === 'lead' ? ['remind', 'notify'] as const : ['reply', 'remind', 'notify'] as const).map(x => <Chip key={x} label={ruleThen(x)} active={(draft.then ?? 'reply') === x} color={k.accent} onPress={() => setDraft(d => ({ ...d, then: x }))} />)}</View>
      {draft.then === 'remind' ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: 8 }}>{([30, 60, 180, 1440] as const).map(n => <Chip key={n} label={waitName($t, n)} active={(draft.inMin ?? 60) === n} color={k.accent} onPress={() => setDraft(d => ({ ...d, inMin: n }))} />)}</View> : null}
      {(draft.then ?? 'reply') !== 'reply' ? null : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6, marginBottom: 8 }}>{(['suggest', 'approve', 'auto'] as const).map(x => <Chip key={x} label={modeName($t, x)} active={draft.mode === x} color={k.accent} onPress={() => setDraft(d => ({ ...d, mode: x }))} />)}</View>}
      {(draft.then ?? 'reply') === 'reply' && draft.mode === 'auto' ? <Row title={$t('app.screens.RjiRules.auto_needs', 'RAJI only sends by itself where you allow that')} sub={$t('app.screens.RjiRules.auto_open', 'Open “What RAJI may do”')} onPress={() => navigation.navigate('RjiSettings', { tab: 'approvals' })} /> : null}
      {draft.kind === 'lead' ? null : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6, marginBottom: 8 }}>{(['always', 'away', 'keywords'] as const).map(x => <Chip key={x} label={whenName($t, x)} active={draft.when === x} color={k.accent} onPress={() => setDraft(d => ({ ...d, when: x }))} />)}</View>}
      {draft.when === 'keywords' ? <Field label={$t('app.screens.RjiRules.kw', 'Keywords, comma separated')} value={kw} onChangeText={setKw} /> : null}
      <Field label={(draft.then ?? 'reply') === 'reply' ? $t('app.screens.RjiRules.text', 'Reply text (empty: RAJI writes one from your memory)') : $t('app.screens.RjiRules.note', 'What to tell me (optional)')} value={draft.text ?? ''} onChangeText={v => setDraft(d => ({ ...d, text: v }))} multiline />
      <Btn small title={$t('app.screens.RjiRules.add', 'Add rule')} disabled={busy || (draft.when === 'keywords' && !words.length)} onPress={() => save({ ...draft, keywords: draft.when === 'keywords' ? words : [] }, () => { setKw(''); setDraft(d => ({ ...d, text: '' })); })} /></Card>
    {(items ?? []).map(r => <Card key={r.id}><ToggleRow label={`${ruleKind(r.kind)}: ${ruleThen(r.then ?? 'reply')}`} value={r.on} onChange={v => save({ ...r, on: v })} />
      <Text style={[T.small, { color: k.soft }]}>{ruleWords($t, r)}</Text>
      <Text style={[T.body, { color: k.ink, marginTop: 4 }]}>{r.text ? `“${r.text}”` : (r.then ?? 'reply') === 'reply' ? $t('app.screens.RjiRules.raji_writes', 'RAJI writes the reply') : ''}</Text>
      <Btn small kind="ghost" title={$t('app.screens.RjiRules.delete', 'Delete')} disabled={busy} style={{ alignSelf: 'flex-start', marginTop: 6 }} onPress={() => drop(r)} /></Card>)}
    <WaitFor k={k} when={when} show={show} />
    {runs.length ? <Card><Head soft={k.soft}>{$t('app.screens.RjiRules.runs', 'WHAT MY RULES DID')}</Head>{runs.slice(0, 20).map((r, i) => <Row key={i} title={`${ruleKind(r.kind)}${r.from ? ' · @' + r.from : ''}`} sub={`${ruleDid(r.did)} · ${when(r.at)}`} />)}</Card> : null}
  </Screen>{toast}</View>;
}

export function RjiTasks() {
  const on = useConfig(x => (x.cfg.features as any).rji === true); const k = useSky(); const { toast, show } = useToast();
  const [items, setItems] = useState<Task[] | null>(null); const [err, setErr] = useState<string | null>(null); const [text, setText] = useState(''); const [at, setAt] = useState(''); const [daily, setDaily] = useState(false); const [extra, setExtra] = useState<TaskExtra>({}); const [more, setMore] = useState(NO_MORE); const [busy, setBusy] = useState(false);
  const load = () => call<{ items: Task[] } & TaskExtra>('GET', '/rji/tasks').then(r => { setItems(r.items); setExtra(r); }).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb18', 'Could not load')));
  useEffect(() => { if (on) load(); }, [on]);
  const add = () => { if (busy || !at.trim()) return; setBusy(true); setErr(null);
    call('POST', '/rji/tasks', { action: text.trim() ? 'remind' : 'summary', when: at.trim(), text: text.trim(), trigger: daily ? 'daily' : 'at', ...(extra.full ? { priority: more.priority, ...(more.deadline.trim() ? { deadline: more.deadline.trim() } : {}), ...(daily && more.untilDays ? { untilDays: more.untilDays } : {}) } : {}) })
      .then(() => { show($t('app.screens.RjiAi.planned', 'Planned')); setText(''); setAt(''); setMore(NO_MORE); return load(); }).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb19', 'Not planned'))).finally(() => setBusy(false)); };
  if (!on) return <Screen><Header title={$t("app.screens.RjiAi.rji_ai_tasks", "RAJI Tasks")} /><OffNote text={$t('app.screens.RjiAi.off', 'RAJI is not available right now.')} of={['rji']} /></Screen>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.RjiAi.rji_ai_tasks", "RAJI Tasks")} sub={$t('app.screens.RjiTasks.sub_short', 'RAJI reminds you at the time you choose.')} />
    <RajiOwnWords onStarted={rule => { show(rule ? $t('app.screens.RajiOwn.rule', 'Started. You find it under RAJI Rules.') : $t('app.screens.RajiOwn.started', 'Started')); load(); }} />
    <Card><Field label={$t('app.screens.RjiTasks.text', 'Remind me to…')} value={text} onChangeText={setText} />
      <Field label={$t('app.screens.RjiTasks.when_say', 'When? Tap a time or type it: “at 6 pm”, “kal subah 9 baje”, “in 2 hours”')} value={at} onChangeText={setAt} returnKeyType="done" onSubmitEditing={add} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6, marginBottom: 8 }}>{times($t).map(x => <Chip key={x.say} label={x.name} active={at === x.say} color={k.accent} onPress={() => setAt(x.say)} />)}</View>
      <ToggleRow label={$t('app.screens.RjiTasks.daily', 'Every day at this time')} value={daily} onChange={setDaily} />
      {extra.full ? <MoreFields v={more} set={setMore} accent={k.accent} repeats={daily} /> : null}
      <Btn small title={text.trim() ? $t('app.screens.RjiTasks.add_remind', 'Remind me') : $t('app.screens.RjiTasks.add_summary', 'Tell me what is new then')} disabled={busy || !at.trim()} onPress={add} /></Card>
    <LoadState loading={!items && !err} err={err} onRetry={() => { setErr(null); load(); }} empty={items && items.length === 0 ? $t('app.screens.RjiTasks.empty', 'No tasks yet.') : null} />
    {extra.full && items ? <TaskList items={items as any} extra={extra} k={k} when={when} reload={load} show={show} /> : (items ?? []).map(t => <Card key={t.id}><Row title={t.action === 'remind' ? (t.payload?.text || $t('app.components.RajiTaskList.reminder', 'Reminder')) : t.action === 'summary' ? $t('app.components.RajiTaskList.summary', 'Tell me what is new') : $t('app.components.RajiTaskList.ads', 'Look at my ads')} sub={[when(t.dueAt), taskOften(t.trigger), taskState(t.status), t.error].filter(Boolean).join(' · ')}
      right={t.status === 'waiting' || t.status === 'paused' ? <Chip label={$t("app.screens.RjiAi.remove", "Remove")} color={k.accent} onPress={() => call('DELETE', `/rji/tasks/${t.id}`).then(load).catch(e => setErr(e?.message))} /> : undefined} /></Card>)}
  </Screen>{toast}</View>;
}

export function RjiIntegrations({ navigation }: any) {
  const sites = useConfig(x => (x.cfg.features as any).rjiSites === true);      // the website helper, OFF
  const on = useConfig(x => (x.cfg.features as any).rji === true); const k = useSky(); const { toast, show } = useToast();
  const links = useConfig(x => (x.cfg.features as any).rajiConnectors === true); const guard = useConfig(x => (x.cfg.features as any).rajiSpendGuard === true);      // own accounts, spending limit (owner 21 Dec, OFF)
  const [items, setItems] = useState<Integration[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const [svcs, setSvcs] = useState<Linked[] | null>(null); const [limits, setLimits] = useState<Record<string, Limit> | null>(null); const [task, setTask] = useState(''); const [amt, setAmt] = useState(''); const [busy, setBusy] = useState(false);
  const load = () => call<{ items: Integration[] }>('GET', '/rji/integrations').then(r => setItems(r.items)).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb20', 'Could not load')));
  const loadMore = () => {
    if (links) call<{ services: Linked[] }>('GET', '/rji/connectors').then(r => setSvcs(r.services)).catch(() => setSvcs([]));
    if (guard) call<{ limits: Record<string, Limit> }>('GET', '/rji/spend-limit').then(r => setLimits(r.limits)).catch(() => setLimits({}));
  };
  useEffect(() => { if (on) { load(); loadMore(); } }, [on, links, guard]);
  const act = (fn: () => Promise<unknown>, done?: string) => { setBusy(true); fn().then(() => { if (done) show(done); loadMore(); }).catch(e => show(e?.message ?? $t('app.screens.RjiAi.fb22', 'That did not work'))).finally(() => setBusy(false)); };
  const link = (s: Linked) => act(() => call<{ url: string; say: string }>('GET', `/rji/connect/${s.id}/start`).then(r => { show(r.say); return Linking.openURL(r.url); }));
  const unlink = (s: Linked) => act(() => call('DELETE', `/rji/connectors/${s.id}`), $t('app.screens.RjiIntegrations.unlinked', 'Unlinked. RAJI reads nothing from it any more.'));
  const paise = limitPaise(amt); const mayLimit = !busy && taskOk(task) && paise !== null;
  const setLimit = () => { if (paise === null) return; act(() => call<{ say: string }>('PUT', '/rji/spend-limit', { confirm: true, task: task.trim(), maxPaise: paise }).then(r => { show(r.say); setTask(''); setAmt(''); })); };
  if (!on) return <Screen><Header title={$t("app.screens.RjiAi.connected_apps", "Connected apps")} /><OffNote text={$t('app.screens.RjiAi.off', 'RAJI is not available right now.')} of={['rji']} /></Screen>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.RjiAi.connected_apps", "Connected apps")} sub={$t('app.screens.RjiIntegrations.sub_short', 'What RAJI may read and reply to. An app can be connected here as soon as it really works.')} />
    <LoadState loading={!items && !err} err={err} onRetry={() => { setErr(null); load(); }} />
    {sites ? <Card onPress={() => navigation.navigate('RjiSites')}><Row icon="globe" title={$t('app.screens.RjiSites.title', 'Help with websites')} sub={$t('app.screens.RjiSites.entry', 'RAJI reads a page or fills a form; you send and pay yourself')} /></Card> : null}
    {(items ?? []).map(i => <Card key={i.id}><Row title={i.name} sub={i.status === 'unavailable' ? (i.error ?? $t('app.screens.RjiAi.fb21', 'Not available')) : [i.status === 'connected' ? $t('app.screens.RjiIntegrations.on', 'Connected') : $t('app.screens.RjiIntegrations.off', 'Not connected'), ...i.permissions].join(' · ')}
      right={i.status === 'unavailable' ? <Tag label={$t("app.screens.RjiAi.unavailable", "Unavailable")} color={k.soft} bg={k.surface} /> : <Chip label={i.status === 'connected' ? $t('app.screens.RjiIntegrations.disconnect', 'Disconnect') : $t('app.screens.RjiIntegrations.connect', 'Connect')} active={i.status === 'connected'} color={k.accent} onPress={() => call('PUT', `/rji/integrations/${i.id}`, { on: i.status !== 'connected' }).then(() => { show($t('app.screens.RjiAi.saved', 'Saved')); load(); }).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb22', 'Not saved')))} />} /></Card>)}
    {links ? <><Head soft={k.soft}>{$t('app.screens.RjiIntegrations.own', 'Your own accounts')}</Head><Text style={[T.small, { color: k.soft, marginBottom: S.sm }]}>{$t('app.screens.RjiIntegrations.own_sub', 'You sign in on that service’s own page. RAJI may read, never send or change. Unlink any time.')}</Text>
      {svcs === null ? <LoadState loading /> : svcs.length === 0 ? <Card><Text style={[T.small, { color: k.soft }]}>{$t('app.screens.RjiIntegrations.none_open', 'No service is open yet.')}</Text></Card>
        : svcs.map(s => <Card key={s.id}><Row title={s.name} sub={linkLine(s, $t, date)} right={s.open ? <Chip label={s.linked ? $t('app.screens.RjiIntegrations.unlink', 'Unlink') : $t('app.screens.RjiIntegrations.link', 'Link')} active={s.linked} color={k.accent} onPress={() => (s.linked ? unlink(s) : link(s))} /> : undefined} /></Card>)}</> : null}
    {guard ? <><Head soft={k.soft}>{$t('app.screens.RjiIntegrations.limit', 'Spending limit for one task')}</Head><Text style={[T.small, { color: k.soft, marginBottom: S.sm }]}>{$t('app.screens.RjiIntegrations.limit_sub', 'One amount for one named task, used once. RAJI never pays: you pay in your own app, and it stops at this amount.')}</Text>
      <Card><Field label={$t('app.screens.RjiIntegrations.task', 'Task')} placeholder={$t('app.screens.RjiIntegrations.task_eg', 'Train ticket')} value={task} onChangeText={setTask} maxLength={60} />
        <Field label={$t('app.screens.RjiIntegrations.most', 'Most, in rupees')} placeholder="250" value={amt} onChangeText={setAmt} keyboardType="decimal-pad" maxLength={10} />
        <Btn small title={$t('app.screens.RjiIntegrations.set', 'Set the limit')} disabled={!mayLimit} onPress={setLimit} /></Card>
      {limits === null ? <LoadState loading /> : Object.keys(limits).length === 0 ? <Text style={[T.small, { color: k.soft, marginBottom: S.sm }]}>{$t('app.screens.RjiIntegrations.no_limits', 'No limit set. Without one, RAJI may not spend anything.')}</Text>
        : Object.entries(limits).map(([name, l]) => <Card key={name}><Row title={name} sub={limitLine(l, amount, $t)} right={<Chip label={$t('app.screens.RjiIntegrations.drop', 'Remove')} color={k.accent} onPress={() => act(() => call('DELETE', `/rji/spend-limit/${encodeURIComponent(name)}`))} />} /></Card>)}</> : null}
  </Screen>{toast}</View>;
}


// ---------------------------------------------------------------- RAJI Shield (R192): what was flagged for me, and "is this real?"
type Flag = { id: string; at: number; kind: string; from?: string | null; level: 'caution' | 'warning' | 'danger'; categories: string[]; why: string[] };
type Verdict = { level: string; categories: string[]; why: string[]; advice: string; safeReply: string | null; documentNote?: string; paymentNote?: string };
export function RjiShield() {
  const on = useConfig(x => (x.cfg.features as any).rji === true && (x.cfg.features as any).rjiShield === true); const k = useSky(); const { toast, show } = useToast();
  const [items, setItems] = useState<Flag[] | null>(null); const [err, setErr] = useState<string | null>(null); const [limits, setLimits] = useState('');
  const [text, setText] = useState(''); const [kind, setKind] = useState<'message' | 'payment' | 'document' | 'link' | 'contact'>('message'); const [v, setV] = useState<Verdict | null>(null); const [busy, setBusy] = useState(false);
  const load = () => call<{ items: Flag[]; limits: string }>('GET', '/rji/shield').then(r => { setItems(r.items); setLimits(r.limits); }).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb23', 'Could not load')));
  useEffect(() => { if (on) load(); }, [on]);
  if (!on) return <Screen><Header title={$t("app.screens.RjiAi.rji_shield", "RAJI Shield")} /><OffNote text={$t('app.screens.RjiShield.off', 'RAJI Shield is not available right now.')} of={['rji', 'rjiShield']} /></Screen>;
  const tone = (l: string) => l === 'danger' ? C.pink : l === 'warning' ? C.warn : k.accent;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.RjiAi.rji_shield", "RAJI Shield")} sub={$t('app.screens.RjiShield.subtitle', 'Scam, phishing and threat signs in what you receive. Fixed rules; nothing of yours is read beyond what LoopVib already stores.')} />
    <FamilyControls />
    <Card><Text style={[T.tiny, { color: k.soft }]}>{$t('app.screens.RjiShield.check', 'IS THIS REAL?')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6, marginBottom: 8 }}>{checkKinds($t).map(([x, name]) => <Chip key={x} label={name} active={kind === x} color={k.accent} onPress={() => setKind(x as typeof kind)} />)}</View>
      <Field placeholder={$t('app.screens.RjiShield.paste', 'Paste the message, link or request here')} value={text} onChangeText={setText} multiline />
      <Btn small title={$t('app.screens.RjiShield.ask', 'Check')} disabled={busy || !text.trim()} onPress={() => { setBusy(true); setErr(null); setV(null); call<Verdict>('POST', '/rji/shield/check', { text: text.trim(), kind }).then(setV).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb24', 'Not checked'))).finally(() => setBusy(false)); }} />
      {v ? <View style={{ marginTop: 8 }}><Tag label={levelName($t, v.level)} color={v.level === 'none' ? k.accent : tone(v.level)} bg={k.surface} />
        {v.why.length ? <Text style={[T.small, { color: k.soft, marginTop: 4 }]}>{v.why.join(' · ')}</Text> : null}
        {v.advice ? <Text style={[T.body, { color: k.ink, marginTop: 4 }]}>{v.advice}</Text> : null}
        {v.documentNote ? <Text style={[T.small, { color: k.soft, marginTop: 4 }]}>{v.documentNote}</Text> : null}{v.paymentNote ? <Text style={[T.small, { color: k.soft, marginTop: 4 }]}>{v.paymentNote}</Text> : null}
        {v.safeReply ? <Btn small kind="ghost" title={$t('app.screens.RjiShield.copy_safe', 'Copy a safe reply')} onPress={() => { Clipboard.setStringAsync(v.safeReply!).then(() => show($t('app.screens.RjiShield.safe_copied', 'Copied. Paste it as your answer.'))).catch(() => setErr($t('app.screens.RjiShield.not_copied', 'It could not be copied. Please try again.'))); }} /> : null}</View> : null}
    </Card>
    <LoadState loading={!items && !err} err={err} onRetry={() => { setErr(null); load(); }} empty={items && items.length === 0 ? $t('app.screens.RjiShield.empty', 'Nothing flagged. You will see a warning here and a notification when a message or comment looks like a scam.') : null} />
    {(items ?? []).map(f => <Card key={f.id}><Row title={[levelName($t, f.level), foundIn($t, f.kind), f.from ? '@' + f.from.replace(/^@/, '') : ''].filter(Boolean).join(' · ')} sub={`${f.why.join(' · ')} · ${when(f.at)}`} tint={tone(f.level)}
      right={<Chip label={$t("app.screens.RjiAi.forget", "Forget")} color={k.accent} onPress={() => call('DELETE', `/rji/shield/${f.id}`).then(load).catch(e => setErr(e?.message))} />} /></Card>)}
    {limits ? <Text style={[T.small, { color: k.soft, marginTop: 8 }]}>{limits}</Text> : null}
  </Screen>{toast}</View>;
}


type AgentAnswer = { handledBy: 'rji' | 'person'; kind: string; say: string; actions?: { label: string; url?: string }[]; lang: string; heard?: string; speak?: Speak | null; team?: { online: boolean }; ticket?: { code: string; id?: string } | null; next?: SupportAnswer['next']; contacts?: Channels };
type SupportAnswer = { answer: string | null; say: string; label: string; lang: string; /** 14416 and 112 under the care answer */ actions?: { label: string; url?: string }[]; escalate?: boolean; source?: { slug: string; title: string }; more?: { slug: string; title: string }[]; next?: { ticket: boolean; category: string; subject: string }; ticket?: { code: string; id?: string } | null; contacts?: Channels; speak?: Speak | null; heard?: string; howTo?: { module: string; name: string; video: string }; designs?: { id: string; set: string; name: string }[] };
/** "Do it for me": RAJI plans one setting change; the person confirms, and can undo. The request goes to the setting's own route. */
function DoIt({ text, busy }: { text: string; busy: boolean }) {
  const k = useSky(); const navigation = useNavigation<any>(); const [p, setP] = useState<Plan | null>(null); const [state, setState] = useState<'idle' | 'working' | 'done' | 'undone'>('idle'); const [err, setErr] = useState<string | null>(null);
  const plan = () => { setErr(null); setState('working'); call<Plan>('POST', '/rji/do', { text }).then(r => { setP(r); setState('idle'); }).catch(e => { setP(null); setErr(e?.message ?? $t('app.screens.RjiAi.fb25', 'Not answered')); setState('idle'); }); };
  const send = (which: 'do' | 'undo') => { const r = p?.[which]; if (!p || !r || !(which === 'do' ? step(p) === 'confirm' : canUndo(p))) return; setErr(null); setState('working');
    call('' + r.method as any, r.path, r.body).then(() => setState(which === 'do' ? 'done' : 'undone')).catch(e => { setErr(e?.message ?? $t('app.screens.RjiAi.fb26', 'Not changed')); setState(which === 'do' ? 'idle' : 'done'); }); };
  const s = p ? step(p) : 'none';
  return <Card><Text style={[T.small, { color: k.soft }]}>{$t('app.screens.RjiDoIt.sub', 'RAJI can change a setting for you. For example, type “turn on screenshot protection”. Nothing changes until you confirm.')}</Text>
    <View style={{ flexDirection: 'row', gap: 8, marginTop: 6 }}><Btn small kind="ghost" title={$t('app.screens.RjiDoIt.plan', 'Change this setting')} disabled={busy || state === 'working' || text.length < 3} onPress={plan} /></View>
    {p ? <View style={{ marginTop: 8 }}><Text style={[T.body, { color: k.ink }]}>{state === 'done' ? `${$t('app.screens.RjiDoIt.done', 'Changed.')} ${p.name ?? ''}: ${word(p.to)}` : state === 'undone' ? `${$t('app.screens.RjiDoIt.undone', 'Put back as it was.')} ${p.name ?? ''}: ${word(p.from)}` : p.say}</Text>
      {state !== 'done' && state !== 'undone' && optionNames(p).length ? <Text style={[T.small, { color: k.soft, marginTop: 4 }]}>{optionNames(p).join(' · ')}</Text> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>
        {s === 'confirm' && state !== 'done' && state !== 'undone' ? <Btn small title={$t('app.screens.RjiDoIt.confirm', 'Confirm')} disabled={state === 'working'} onPress={() => send('do')} /> : null}
        {state === 'done' && canUndo(p) ? <Btn small kind="ghost" title={$t('app.screens.RjiDoIt.undo', 'Undo')} onPress={() => send('undo')} /> : null}
        {s === 'open' && p.open ? <Btn small kind="ghost" title={$t('app.screens.RjiDoIt.open', 'Open settings')} onPress={() => navigation.navigate(p.open as string)} /> : null}
        {state !== 'done' && state !== 'undone' && s === 'confirm' ? <Btn small kind="ghost" title={$t('app.screens.RjiDoIt.cancel', 'Cancel')} onPress={() => setP(null)} /> : null}</View></View> : null}
    {err ? <Text style={[T.small, { color: C.pink, marginTop: 4 }]}>{err}</Text> : null}</Card>;
}

export function RjiSupport({ route }: any) {
  const nav = useNavigation<any>();
  const on = useConfig(x => (x.cfg.features as any).rji === true && (x.cfg.features as any).rjiSupport === true); const k = useSky(); const { toast } = useToast();
  const [q, setQ] = useState(''); const [a, setA] = useState<SupportAnswer | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [more, setDetails] = useState(''); const [url, setUrl] = useState<string | null>(null);
  const superOn = useConfig(x => (x.cfg.features as any).rjiSuperAgent === true);
  const doIt = useConfig(x => (x.cfg.features as any).rjiEverywhere === true && (x.cfg.features as any).rjiDoIt === true);
  const everywhere = useConfig(x => (x.cfg.features as any).rjiEverywhere === true); const from: string | undefined = route?.params?.screen;   // the screen's name only, never what is on it
  useEffect(() => { const first = route?.params?.q; if (typeof first === 'string' && first) setQ(first); }, []);
  const ask = (text: string, voiceUrl?: string) => { setBusy(true); setErr(null);
    const failed = (m: string) => { const c = careLine(text, shownLang(useConfig.getState().cfg), useConfig.getState().cfg.careRead); if (c) setA({ answer: c.text, say: c.text, lang: c.lang, label: 'RAJI', actions: c.actions }); else setErr(m); };
    if (superOn) { (voiceUrl ? call<AgentAnswer>('POST', '/rji/agent/voice', { url: voiceUrl }) : everywhere ? call<AgentAnswer>('POST', '/rji/ask', { text, screen: from }) : call<AgentAnswer>('POST', '/rji/agent', { text })).then(r => { if (r.heard) setQ(r.heard); if (r.speak?.engine === 'device' && r.speak.text) Speech.speak(r.speak.text, { language: r.speak.lang, rate: r.speak.rate ?? 1 }); else if (r.speak?.engine === 'server' && r.speak.url) setUrl(r.speak.url); setA({ answer: r.kind === 'ticket' ? null : r.say, say: r.say, lang: r.lang, actions: r.actions,
      label: r.handledBy === 'person' ? (r.team?.online ? $t('app.screens.RjiSupport.team_on', 'RAJI · our team is online') : $t('app.screens.RjiSupport.team_away', 'RAJI · our team is away. They answer when they are back.')) : 'RAJI', next: r.ticket ? undefined : r.kind === 'ticket' ? r.next : undefined, ticket: r.ticket, contacts: r.ticket ? undefined : r.contacts }); })
      .catch(e => failed(e?.message ?? $t('app.screens.RjiAi.fb27', 'Not answered'))).finally(() => setBusy(false)); return; }
    (voiceUrl ? call<SupportAnswer>('POST', '/rji/support/voice', { url: voiceUrl }) : call<SupportAnswer>('POST', '/rji/support/ask', { question: text, voice: true }))
      .then(r => { setA(r); if (r.heard) setQ(r.heard); if (r.speak?.engine === 'device' && r.speak.text) Speech.speak(r.speak.text, { language: r.speak.lang, rate: r.speak.rate ?? 1 }); else if (r.speak?.engine === 'server' && r.speak.url) setUrl(r.speak.url); })
      .catch(e => failed(e?.message ?? $t('app.screens.RjiAi.fb28', 'Not answered'))).finally(() => setBusy(false)); };
  const rec = useVoiceRecorder(async f => { try { const up = await uploadMedia(f.uri, 'audio/m4a', 'voice.m4a'); ask('', up.url); } catch (e: any) { setErr(e?.message ?? $t('app.screens.RjiAi.fb29', 'Not sent')); } }, m => setErr(m));
  const hand = React.useRef('');      // Handy answers (OFF): what was tried and what is wanted
  const ticket = () => { if (!a?.next) return; setBusy(true); const details = [hand.current, more.trim()].filter(Boolean).join('\n');
    call<{ ticket?: string; id?: string }>('POST', '/rji/support/ticket', { module: 'glow', category: a.next.category, subject: a.next.subject, details: details.trim().length >= 10 ? details.trim() : `${q} (asked RAJI; no help page matched)` })
      .then(r => { setA(x => (x ? { ...x, say: $t('app.screens.RjiSupport.sent', 'Sent to our team. You get a notice when they answer.'), source: undefined, next: undefined, ticket: { code: r.ticket ?? '', id: r.id } } : x)); setDetails(''); }).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb30', 'Not sent'))).finally(() => setBusy(false)); };
  // A person is always one tap away: when the answer didn't help, and when there was none. The form opens with what was typed.
  const write = () => nav.navigate('ContactSupport', { module: 'glow', category: suggestCategory(q) ?? undefined, subject: q.trim().slice(0, 120), details: q.trim() });
  const writeUs = () => <Btn small kind="ghost" icon="flag" title={a && !err ? $t('app.screens.RjiSupport.not_helped', 'Did not help? Write to our team') : $t('app.screens.RjiSupport.write', 'Write to our team')} style={{ marginTop: 8 }} onPress={write} />;
  useEffect(() => () => { Speech.stop(); }, []);
  if (!on) return <Screen><Header title={$t("app.screens.RjiAi.help_by_rji_ai", "Help by RAJI")} /><OffNote text={$t('app.screens.RjiSupport.off', 'Help by RAJI is not available right now.')} of={['rji', 'rjiSupport']} /></Screen>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.RjiAi.help_by_rji_ai", "Help by RAJI")} sub={$t('app.screens.RjiSupport.sub', 'Ask in your language, by text or voice.')} />
    <Card><Field placeholder={$t('app.screens.RjiSupport.ph', 'What do you need help with?')} value={q} onChangeText={setQ} multiline />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}><Btn small title={$t('app.screens.RjiSupport.ask', 'Ask')} disabled={busy || q.trim().length < 2} onPress={() => ask(q.trim())} />
        <Btn small kind={rec.on ? 'danger' : 'ghost'} title={rec.on ? $t('app.screens.RjiSupport.stop', 'Stop') : $t('app.screens.RjiSupport.speak', 'Speak')} disabled={busy} onPress={() => rec.on ? rec.stop() : rec.start()} /></View></Card>
    {doIt ? <DoIt text={q.trim()} busy={busy} /> : null}
    {a ? <Card><Text style={[T.tiny, { color: k.soft }]}>{a.label}</Text><Text style={[T.body, { color: k.ink, marginTop: 4 }]}>{a.say}</Text>
      {a.actions?.some(x => x.url?.startsWith('tel:')) ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>{a.actions.filter(x => x.url?.startsWith('tel:')).map((x, i) => <Btn key={x.url} small kind={i ? 'ghost' : undefined} icon="bell" title={x.label} onPress={() => { Linking.openURL(x.url!).catch(() => {}); }} />)}</View> : null}
      {a.source ? <Text style={[T.small, { color: k.soft, marginTop: 4 }]}>{$t('app.screens.RjiSupport.from', 'From the help page')} “{a.source.title}”</Text> : null}
      {a.designs?.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 8 }}>{a.designs.map(d => <Chip key={d.id} icon="layers" label={d.name.split(',')[0]} onPress={() => nav.navigate('DesignMaker', { find: d.name.split(',')[0] })} />)}</View> : null}
      {a.howTo?.video ? <OpenInPlayer uri={a.howTo.video} title={$t('app.screens.RjiSupport.how_to', 'How it works')} style={{ marginTop: 8 }} /> : null}
      {a.next?.ticket ? <View style={{ marginTop: 8 }}><HandNote problem={q} onNote={x => { hand.current = x; }} /><Field placeholder={$t('app.screens.RjiSupport.details', 'Add details for our team (optional)')} value={more} onChangeText={setDetails} multiline />
        <Btn small title={$t('app.screens.RjiSupport.ticket', 'Send to our team')} disabled={busy} onPress={ticket} /></View> : null}
      {a.ticket?.id ? <Btn small title={`${$t('app.screens.RjiSupport.open_ticket', 'Open my ticket')} ${a.ticket.code}`} style={{ marginTop: 8 }} onPress={() => nav.navigate('SupportTicket', { id: a.ticket?.id })} /> : null}
      {a.contacts && Object.keys(a.contacts).length ? <View style={{ marginTop: 6 }}><ContactRows channels={a.contacts} /></View> : null}
      {!a.next?.ticket && !a.ticket ? writeUs() : null}</Card> : null}
    {url ? <AudioPlayer url={url} title={$t("app.screens.RjiAi.rji_ai", "RAJI")} start /> : null}
    {err ? <><Text style={[T.small, { color: C.pink }]} accessibilityLiveRegion="polite">{err}</Text>{!a ? writeUs() : null}</> : null}
    <RajiFault />
    <RajiHelpMore navigation={nav} />
    <AccountCard />
  </Screen>{toast}</View>;
}

type StudioCap = { tier: string; clipsPerMonth: number; usedThisMonth: number; maxSec: number; renderer: string; voices: string[]; lipSync: boolean; voiceClone: boolean; hasVoiceSample: boolean; cloneAllowed?: boolean; limits: string[] };
type Clip = { id: string; status: string; at: number; lang: string; sec: number; out?: string | null; error?: string | null; label: string };
export function RjiStudio() {
  const on = useConfig(x => (x.cfg.features as any).rji === true && (x.cfg.features as any).rjiStudio === true); const k = useSky(); const fx = useConfig(x => (x.cfg.features as any).videoRender === true); const { toast, show } = useToast(); const navigation = useNavigation<any>();
  const [cap, setCap] = useState<StudioCap | null>(null); const [clips, setClips] = useState<Clip[] | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [photo, setPhoto] = useState<string | null>(null); const [script, setScript] = useState(''); const [likeness, setLikeness] = useState(false); const [character, setCharacter] = useState(false);
  const given = (useRoute<any>().params ?? {}) as { photoUrl?: string; character?: boolean; who?: string; script?: string }; const [chosen, setPerson] = useState<Who | null>(null), { people } = usePeople('clips', on), person = people ? chosen : null, fine = !person || (!!picsOf(people, person.who, person.wear) && (person.who !== 'mine' || nextFor(people?.mine, person.wear) === 'ready'));
  useEffect(() => { if (typeof given.who === 'string' && given.who) setPerson({ who: given.who, wear: '' }); if (typeof given.script === 'string' && given.script) setScript(given.script.slice(0, 1500)); }, [given.who, given.script]); useEffect(() => { if (typeof given.photoUrl === 'string' && given.photoUrl) { setPhoto(given.photoUrl); setCharacter(given.character === true); } }, [given.photoUrl]);      // from My avatar: the person still says yes to the rest
  const load = () => Promise.all([call<StudioCap>('GET', '/rji/studio/capabilities'), call<{ items: Clip[] }>('GET', '/rji/studio/jobs')]).then(([c, j]) => { setCap(c); setClips(j.items); }).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb31', 'Could not load')));
  useEffect(() => { if (on) load(); }, [on]);
  const pick = async () => { try { const m = await pickMedia('gallery', 'images'); if (!m) return; setBusy(true); const up = await uploadMedia(m.uri, m.mime, m.name); setPhoto(up.url); } catch (e: any) { setErr(e?.message ?? $t('app.screens.RjiAi.fb32', 'Not uploaded')); } finally { setBusy(false); } };
  const make = () => { if (!photo && !person) return; setBusy(true); setErr(null);
    call<Clip & { monthLeft: number }>('POST', '/rji/studio/avatar', person ? { ...(photo ? { photoUrl: photo } : {}), who: person.who, wear: person.wear, script: script.trim() } : { photoUrl: photo, script: script.trim(), likeness, character }).then(r => { show($t('app.screens.RjiAi.queued_left', 'It’s being made. {n} left this month.').replace('{n}', String(r.monthLeft))); setScript(''); return load(); }).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb33', 'Not queued'))).finally(() => setBusy(false)); };
  const recSample = useVoiceRecorder(async f => { try { setBusy(true); const up = await uploadMedia(f.uri, 'audio/m4a', 'sample.m4a');
    await call('POST', '/rji/studio/voice-sample', { url: up.url, consentText: 'This is my own voice and I allow RAJI to clone it for my clips.' }); show($t('app.screens.RjiAi.sample_kept', 'Your voice sample is kept, as you allowed')); await load(); } catch (e: any) { setErr(e?.message ?? $t('app.screens.RjiAi.fb34', 'Not kept')); } finally { setBusy(false); } }, m => setErr(m), 90);
  if (!on) return <Screen><Header title={$t("app.screens.RjiAi.rji_ai_studio", "RAJI Studio")} /><OffNote text={$t('app.screens.RjiStudio.off', 'RAJI Studio is not available right now.')} of={['rji', 'rjiStudio']} /></Screen>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.RjiAi.rji_ai_studio", "RAJI Studio")} sub={person ? $t('app.screens.RjiStudio.sub_person', 'A drawn person says your words in our voice, with subtitles. The mouth moves with the loudness of the voice. Marked as made with RAJI.') : $t('app.screens.RjiStudio.sub', 'A talking clip from your own photo and our voice, with subtitles. Marked as made with RAJI. Lips do not move yet.')} />
    <LoadState loading={!cap && !err} err={err} onRetry={() => { setErr(null); load(); }} />
    {cap ? <>
      <Card><Head soft={k.soft}>{$t('app.screens.RjiStudio.new', 'NEW CLIP')} · {cap.usedThisMonth}/{cap.clipsPerMonth} {$t('app.screens.RjiStudio.month', 'this month')}</Head>
        {people && (people.items.length || people.mine) ? <View style={{ marginTop: 8 }}><PersonPick place="clips" value={person} onChange={setPerson} />{person ? <Btn small kind="ghost" title={$t('app.screens.RjiStudio.no_person', 'Without a drawn person')} onPress={() => setPerson(null)} style={{ alignSelf: 'flex-start' }} /> : null}</View> : null}
        <Btn small kind="ghost" title={photo ? $t('app.screens.RjiStudio.photook', 'Photo chosen · change') : person ? $t('app.screens.RjiStudio.photo_behind', 'A photo behind (optional)') : $t('app.screens.RjiStudio.photo', 'Choose my photo')} disabled={busy} onPress={pick} style={{ marginTop: 6, marginBottom: 8 }} />
        <Field placeholder={$t('app.screens.RjiStudio.script', 'What the clip should say (any Indian language)')} value={script} onChangeText={setScript} multiline />
        {person ? null : <><ToggleRow label={$t('app.screens.RjiStudio.likeness', 'This is me, or a character I made')} value={likeness} onChange={setLikeness} />
        <ToggleRow label={$t('app.screens.RjiStudio.character', 'It is a drawn character, not a real face')} value={character} onChange={setCharacter} /></>}
        <Btn small style={{ marginTop: 8 }} title={$t('app.screens.RjiStudio.make', 'Make the clip')} disabled={busy || script.trim().length < 10 || (person ? !fine : !photo || !likeness)} onPress={make} />
        {cap.limits.map(l => <Text key={l} style={[T.small, { color: k.soft, marginTop: 2 }]}>• {l}</Text>)}</Card>
      {cap.voiceClone || cap.hasVoiceSample ? <Card><Head soft={k.soft}>{$t('app.screens.RjiStudio.voice', 'MY VOICE')}</Head>
        <Text style={[T.small, { color: k.soft, marginTop: 4 }]}>{cap.voiceClone ? $t('app.screens.RjiStudio.cloneon', 'Voice clone is on.') : $t('app.screens.RjiStudio.cloneoff', 'Copying your voice is not available yet. You may keep a 20–90 s sample of your own voice now; you are asked again before it is ever used.')}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}><Btn small kind={recSample.on ? 'danger' : 'ghost'} title={recSample.on ? $t('app.screens.RjiStudio.stop', 'Stop') : cap.hasVoiceSample ? $t('app.screens.RjiStudio.rerecord', 'Record again') : $t('app.screens.RjiStudio.record', 'Record my sample')} disabled={busy} onPress={() => recSample.on ? recSample.stop() : recSample.start()} />
          {cap.hasVoiceSample ? <Btn small kind="ghost" title={$t('app.screens.RjiStudio.delsample', 'Delete sample')} disabled={busy} onPress={() => call('DELETE', '/rji/studio/voice-sample').then(load).catch(e => setErr(e?.message))} /> : null}</View>
        {cap.voiceClone && cap.hasVoiceSample ? <Btn small kind="ghost" style={{ marginTop: 6 }} disabled={busy} title={cap.cloneAllowed ? $t('app.screens.RjiStudio.clone_off', 'Stop using my cloned voice') : $t('app.screens.RjiStudio.clone_on', 'Use my own cloned voice in my clips')}
          onPress={() => call<{ note: string }>('POST', '/rji/studio/voice-sample/allow-clone', { allow: !cap.cloneAllowed, consentText: 'This is my own voice and I allow RAJI to clone it for my clips.' }).then(r => { show(r.note); return load(); }).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb35', 'Not done')))} /> : null}
        <Text style={[T.tiny, { color: k.soft, marginTop: 4 }]}>{$t('app.screens.RjiStudio.consent', 'Say: “This is my own voice and I allow RAJI to clone it for my clips.”')}</Text></Card> : null}
      {(clips ?? []).map(c => <Card key={c.id}><Row title={`${clipState($t, c.status)} · ${c.sec} s`} sub={`${c.label} · ${when(c.at)}${c.error ? ' · ' + c.error : ''}`} tint={c.status === 'done' ? k.accent : k.soft}
        right={<View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{c.out ? <Chip label={$t('app.screens.RjiStudio.post', 'Post')} color={k.accent} onPress={() => navigation.navigate('NewPost', { mediaUrl: c.out, aiMade: true })} /> : null}{c.out && fx ? <Chip label={$t('app.screens.RjiStudio.edit', 'Edit')} color={k.accent} onPress={() => navigation.navigate('StudioFx', { mediaUrl: c.out })} /> : null}<Chip label={$t('app.screens.RjiStudio.delete', 'Delete')} color={k.accent} onPress={() => call('DELETE', `/rji/studio/jobs/${c.id}`).then(load).catch(e => setErr(e?.message))} /></View>} /></Card>)}
    </> : null}
  </Screen>{toast}</View>;
}

type AdCamp = { id: string; name: string; status: string; objective: string; spentText: string; budgetText: string; budget: number; impressions: number; clicks: number; cpm: number | null; cpc: number | null; ctr: number | null; pctSpent: number; recommendations: { kind: string; text: string }[] };
type AdsOverview = { business: { id: string; name: string; status: string } | null; campaigns: AdCamp[]; totals?: { spentText: string; impressions: number; clicks: number }; message?: string; tier: string };

export function RjiAds({ navigation, route }: any) {
  const on = useConfig(x => (x.cfg.features as any).rji === true); const k = useSky(); const { toast, show } = useToast();
  const [ov, setOv] = useState<AdsOverview | null>(null); const [err, setErr] = useState<string | null>(null);
  const [goal, setGoal] = useState('reach'); const [idea, setIdea] = useState(typeof route?.params?.idea === 'string' ? route.params.idea.slice(0, 600) : ''); const [budget, setBudget] = useState(''); const [days, setDays] = useState('7'); const [busy, setBusy] = useState(false);
  const [newBudget, setNewBudget] = useState<Record<string, string>>({}); const [confirmCid, setConfirmCid] = useState<string | null>(null);
  const load = () => call<AdsOverview>('GET', '/rji/ads/overview').then(setOv).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb36', 'Could not load')));
  useEffect(() => { if (on) load(); }, [on]);
  if (!on) return <Screen><Header title={$t("app.screens.RjiAi.rji_ai_advertising", "RAJI Advertising")} /><OffNote text={$t('app.screens.RjiAi.off', 'RAJI is not available right now.')} of={['rji']} /></Screen>;
  const makeDraft = () => {
    const b = parseInt(budget, 10); if (!idea.trim() || !b) { setErr($t('app.screens.RjiAi.idea_and_budget_first', 'Write an idea and a budget first')); return; }
    setBusy(true); setErr(null);
    call('POST', '/rji/ads/draft', { goal, idea: idea.trim(), budget: b, days: parseInt(days, 10) || 7 })
      .then(() => { show($t('app.screens.RjiAi.draft_in_ads_manager', 'The draft is in Ads Manager')); setIdea(''); setBudget(''); load(); }).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb37', 'Not made'))).finally(() => setBusy(false));
  };
  const changeBudget = (c: AdCamp) => {
    const b = parseInt(newBudget[c.id] ?? '', 10); if (!b) { setErr($t('app.screens.RjiAi.new_budget_first', 'Type the new budget first')); return; }
    if (confirmCid !== c.id) { setConfirmCid(c.id); return; }                                   // first tap asks, second confirms (high risk)
    call('POST', `/rji/ads/${c.id}/budget`, { budget: b, confirm: true }).then(() => { show($t('app.screens.RjiAi.budget_changed', 'Budget changed')); setConfirmCid(null); load(); }).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb38', 'Not changed')));
  };
  const b = ov?.business;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.RjiAi.rji_ai_advertising", "RAJI Advertising")} sub={$t('app.screens.RjiAds.sub', 'RAJI drafts and reads your ads. Nothing is submitted or spent without you.')} />
    <View style={{ flexDirection: 'row', marginBottom: 8 }}><Chip label={$t('app.screens.RjiAds.manual', 'Ads Manager')} color={k.accent} onPress={() => navigation.navigate('Business')} /></View>
    {err && OWN_OFF.test(err) ? <Card><Text style={[T.body, { color: k.ink }]}>{err}</Text>
      <TurnOnHere sw="ads" onDone={() => { setErr(null); load(); }} onErr={setErr} /></Card>
      : <LoadState loading={!ov && !err} err={err} onRetry={() => { setErr(null); load(); }} />}
    {ov && !b ? <Card><Text style={[T.body, { color: k.ink }]}>{ov.message ?? $t('app.screens.RjiAi.no_biz', 'No business account yet.')}</Text>
      <Btn small title={$t('app.screens.RjiAds.open', 'Open Ads Manager')} style={{ marginTop: 8 }} onPress={() => navigation.navigate('Business')} /></Card> : null}
    {b ? <>
      <Card><Text style={[T.tiny, { color: k.soft }]}>{b.name.toUpperCase()}</Text>
        {ov?.totals ? <Text style={[T.body, { color: k.ink, marginTop: 4 }]}>{$t("app.screens.RjiAi.spent", "Spent")} {ov.totals.spentText} · {ov.totals.impressions} {$t("app.screens.RjiAi.views", "views ·")} {ov.totals.clicks} {$t("app.screens.RjiAi.taps", "taps")}</Text> : null}
        <Text style={[T.tiny, { color: k.soft, marginTop: 4 }]}>{$t("app.screens.RjiAi.verified_counts_from_vibeloop_ad_events_", "Verified counts from LoopVib ad events. No made-up numbers.")}</Text></Card>
      <Card><Head soft={k.soft}>{$t('app.screens.RjiAds.draftnew', 'DRAFT A CAMPAIGN')}</Head>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6, marginBottom: 8 }}>{adGoals($t).map(([g, lbl]) => <Chip key={g} label={lbl} active={goal === g} color={k.accent} onPress={() => setGoal(g)} />)}</View>
        <Field label={$t('app.screens.RjiAds.idea', 'What is the ad about?')} value={idea} onChangeText={setIdea} multiline />
        <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 8 }}>
          <View style={{ flex: 1 }}><Field label={$t('app.screens.RjiAds.budget', 'Budget (₹)')} value={budget} onChangeText={setBudget} keyboardType="number-pad" /></View>
          <View style={{ flex: 1 }}><Field label={$t('app.screens.RjiAds.days', 'Days')} value={days} onChangeText={setDays} keyboardType="number-pad" /></View></View>
        <Btn small title={busy ? '…' : $t('app.screens.RjiAds.make', 'Make a draft')} disabled={busy} style={{ marginTop: 8 }} onPress={makeDraft} />
        <Text style={[T.tiny, { color: k.soft, marginTop: 6 }]}>{$t("app.screens.RjiAi.a_draft_only_review_it_and_send_it_for_r", "A draft only. Review it and send it for review yourself; nothing is spent until approved and funded.")}</Text></Card>
      {(ov?.campaigns ?? []).map(c => <Card key={c.id}>
        <Row title={`${c.name || $t('app.screens.RjiAds.no_name', 'No name yet')} · ${campState($t, c.status)}`} sub={$t('app.screens.RjiAds.spent_of', '{a} of {b} spent ({n}%)').replace('{a}', c.spentText).replace('{b}', c.budgetText).replace('{n}', String(c.pctSpent))} tint={c.pctSpent >= 80 ? k.accent : k.soft} />
        <Text style={[T.tiny, { color: k.soft }]}>{c.impressions} {$t("app.screens.RjiAi.views", "views ·")} {c.clicks} {$t("app.screens.RjiAi.taps", "taps")}{c.cpc != null ? ` · ${$t('app.screens.RjiAds.per_tap', '{n} for each tap').replace('{n}', rupees(c.cpc))}` : ''}</Text>
        {c.recommendations.map((r, i) => <Text key={i} style={[T.small, { color: k.ink, marginTop: 4 }]}>• {r.text}</Text>)}
        {c.status === 'draft' || c.status === 'changes' ? <FieldRow style={{ gap: 8, marginTop: 8 }}>
          <View style={{ flex: 1 }}><Field label={$t('app.screens.RjiAds.newbudget', 'New budget (₹)')} value={newBudget[c.id] ?? ''} onChangeText={v => { setNewBudget(s => ({ ...s, [c.id]: v })); setConfirmCid(null); }} keyboardType="number-pad" /></View>
          <Btn small kind={confirmCid === c.id ? 'ink' : 'ghost'} title={confirmCid === c.id ? $t('app.screens.RjiAds.confirm', 'Confirm') : $t('app.screens.RjiAds.change', 'Change')} onPress={() => changeBudget(c)} /></FieldRow> : null}
      </Card>)}
    </> : null}
  </Screen>{toast}</View>;
}

type Assist = { marks?: Mark[]; factsChanged?: string[]; kind: string; available: boolean; text: string | null; items: string[]; note: string | null; found?: { text: string; when: string; dueAt: number }[] };
const XLATE_LANGS: [string, string][] = [['en', 'English'], ['hi', 'हिन्दी'], ['ta', 'தமிழ்'], ['te', 'తెలుగు'], ['bn', 'বাংলা'], ['mr', 'मराठी'], ['gu', 'ગુજરાતી'], ['kn', 'ಕನ್ನಡ'], ['ml', 'മലയാളം'], ['pa', 'ਪੰਜਾਬੀ']];

export function RjiWrite() {
  const on = useConfig(x => (x.cfg.features as any).rji === true && (x.cfg.features as any).rjiAssist === true); const k = useSky(); const { toast, show } = useToast();
  const [text, setText] = useState(''); const [kind, setKind] = useState('summary'); const [tone, setTone] = useState('friendly'); const [doc, setDoc] = useState('email'); const [out, setOut] = useState<Assist | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const xlateOn = useConfig(x => (x.cfg.features as any).rjiTranslate === true); const manyOn = useConfig(x => (x.cfg.features as any).rajiManyLangs === true); const [to, setTo] = useState('hi'); const isX = kind === 'translate' || kind === 'script';
  if (!on) return <Screen><Header title={$t("app.screens.RjiAi.writing_help", "Writing help")} /><OffNote text={$t('app.screens.RjiWrite.off', 'Writing help by RAJI is not available right now.')} of={['rji', 'rjiAssist']} /></Screen>;
  const go = () => { if (busy) return; setBusy(true); setErr(null); setOut(null);
    (isX ? call<{ available: boolean; text: string | null; note: string | null }>('POST', kind === 'translate' ? '/rji/translate' : '/rji/transliterate', { text: text.trim(), to }).then(r => ({ kind, items: [], ...r } as Assist))
      : call<Assist>('POST', '/rji/assist', { kind, text: text.trim(), ...(kind === 'tone' ? { tone } : {}), ...(kind === 'draft' ? { doc } : {}) }, 60000)).then(setOut).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb39', 'Not done'))).finally(() => setBusy(false)); };
  const remind = (f: { text: string; when: string; dueAt: number }) => call('POST', '/rji/tasks', { action: 'remind', when: f.when, text: f.text, trigger: 'at' }).then(() => show($t('app.screens.RjiAi.reminder_set', 'Reminder set'))).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb40', 'Not set')));
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.RjiAi.writing_help", "Writing help")} sub={$t('app.screens.RjiWrite.sub', 'Paste text; RAJI works only on what you paste and keeps none of it.')} />
    <Card><Field placeholder={$t('app.screens.RjiWrite.ph', 'Paste or type the text')} value={text} onChangeText={setText} multiline />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6, marginBottom: 8 }}>{[...assistKinds($t), ...(xlateOn ? xlateKinds($t) : [])].map(([id, lbl]) => <Chip key={id} label={lbl} active={kind === id} color={k.accent} onPress={() => setKind(id)} />)}</View>
      {isX ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6, marginBottom: 8 }}>{XLATE_LANGS.filter(([c]) => kind === 'translate' || c !== 'en').map(([c, n]) => <Chip key={c} label={n} active={to === c} color={k.accent} onPress={() => setTo(c)} />)}</View> : null}
      {kind === 'draft' ? <><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: 8 }}>{docNames($t).map(([id, n]) => <Chip key={id} label={n} active={doc === id} color={k.accent} onPress={() => setDoc(id)} />)}</View>
        <Text style={[T.small, { color: k.soft }]}>{$t('app.screens.RjiWrite.points', 'Type your points above, one on each line. RAJI adds no names, prices or dates of its own.')}</Text></> : null}
      {kind === 'tone' ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6, marginBottom: 8 }}>{toneNames($t).map(([x, n]) => <Chip key={x} label={n} active={tone === x} color={k.accent} onPress={() => setTone(x)} />)}</View> : null}
      <Btn small title={busy ? '…' : $t('app.screens.RjiWrite.go', 'Go')} disabled={busy || text.trim().length < 2} style={{ marginTop: 8 }} onPress={go} />
      {kind === 'translate' && xlateOn && manyOn ? <View style={{ marginTop: 16 }}><RajiManyLangs text={text} langs={XLATE_LANGS} k={k} onCopied={() => show($t('app.screens.RjiAi.copied', 'Copied'))} /></View> : null}</Card>
    {out ? <Card><Text style={[T.tiny, { color: k.soft }]}>{$t("app.screens.RjiAi.rji_ai", "RAJI")}</Text>
      {out.marks && changes(out.marks) ? <RajiMarks marks={out.marks} facts={out.factsChanged} note={out.note} k={k} onCopied={() => show($t('app.screens.RjiAi.copied', 'Copied'))} />
        : out.available && out.text ? <><Text style={[T.body, { color: k.ink, marginTop: 4 }]}>{out.text}</Text>
        <Btn small kind="ghost" title={$t('app.screens.RjiWrite.copy', 'Copy')} style={{ marginTop: 8 }} onPress={() => Clipboard.setStringAsync(out.text ?? '').then(() => show($t('app.screens.RjiAi.copied', 'Copied')))} />{out.kind === 'draft' && out.note ? <Text style={[T.small, { color: k.soft, marginTop: 6 }]}>{out.note}</Text> : null}</> : <Text style={[T.small, { color: k.ink, marginTop: 4 }]}>{out.note}</Text>}
      {(out.found ?? []).map((f, i) => <Row key={i} title={f.text} sub={when(f.dueAt)} right={<Chip label={$t('app.screens.RjiWrite.remind', 'Remind me')} color={k.accent} onPress={() => remind(f)} />} />)}</Card> : null}
    {err ? <Text style={[T.small, { color: C.pink }]}>{err}</Text> : null}
  </Screen>{toast}</View>;
}
