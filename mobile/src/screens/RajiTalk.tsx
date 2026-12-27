// Talk with RAJI, like a call (RAJI command section 11; release 23; features.rajiTalk OFF, needs rji + rjiChat + rjiVoice and the person's own voice and
// microphone switches). Speech becomes words on this phone only; RAJI's answer is read out by the phone's own voice. No sound leaves the phone.
// Not saved unless the person keeps voice transcripts (RAJI settings, Voice). Leaving the app ends it: RAJI never listens here in the background.
import { vfs } from '../theme/tokens';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AppState, Platform, View } from 'react-native';
import * as Speech from 'expo-speech';
import { useFocusEffect } from '@react-navigation/native';
import { t as $t, useConfig, useShownLang, useSwitch } from '../lib/config';
import { call } from '../lib/api';
import { permitted } from '../lib/pushTry';
import { RajiScreen } from '../components/RajiScreen';
import { useHearMe } from '../components/RajiCallLayer';
import { afterHalt, clock, heardOver, micOpen, saysBye, talkState } from '../lib/rajiTalk';
import { tempTurns, type ChatLine } from '../lib/rajiChat';
import { helpHear } from '../lib/hearHelp';
import { speakLang, type Deaf } from '../lib/speechLang';
import { RajiWait } from '../components/RajiWait';
import { BrandRing } from '../components/BrandMark';
import { Fx, useMotion } from '../lib/motion';
import { SpeakLang } from '../components/SpeakLang';
import { Btn, Field, Header, Screen, ToggleRow } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { dateTime } from '../lib/locale';
import { inkOn } from '../lib/contrast';
import { Card, Text, Care } from './rjiKit';
import { useSkyline } from '../theme/skylineHooks';
import { C, S, T } from '../theme/tokens';
import { OrbLook } from '../components/engines/live27/craft';

type Ask = { do: 'remind' | 'remember'; text: string; when?: string | null; dueAt?: number | null; trigger?: 'at' | 'daily' | 'weekly' };
type Mine = { switches: Record<string, boolean>; lang: string; saveVoiceTranscripts?: boolean; speechRate?: number };
export const talkOn = (f: any) => ['rji', 'rjiChat', 'rjiVoice', 'rajiTalk'].every(k => f?.[k] === true);
const canHear = () => { if (Platform.OS === 'web') return false; try { return require('expo-speech-recognition').ExpoSpeechRecognitionModule?.supportsOnDeviceRecognition?.() === true; } catch { return false; } };

export function RajiTalk({ navigation }: any) {
  const on = useConfig(x => talkOn(x.cfg.features)), over = useConfig(x => (x.cfg.features as any).rajiTalkOver === true); const said = useRef(''), cut = useRef(false); const sky = useSkyline('glow'); const accent = sky?.c.accent ?? C.violet, ink = sky?.c.ink ?? C.ink, soft = sky?.c.inkSoft ?? C.inkSoft;
  const [mine, setMine] = useState<Mine | null>(null); const [err, setErr] = useState<string | null>(null); const [can] = useState(canHear);
  const [live, setLive] = useState(false); const [muted, setMuted] = useState(false); const [busy, setBusy] = useState(false); const [speaking, setSpeaking] = useState(false); const [offline, setOffline] = useState(false);
  const [check, setCheck] = useState<Ask | null>(null); const [when, setWhen] = useState(''); const [left, setLeft] = useState<number | null>(null);
  const [sec, setSec] = useState(0); const [lines, setLines] = useState<ChatLine[]>([]); const cid = useRef<string | null>(null); const last = useRef(''); const turn = useRef(0);
  const load = () => { setErr(null); call<Mine>('GET', '/rji/settings').then(setMine).catch(e => setErr(e?.message ?? $t('app.screens.RajiTalk.load', 'Could not load'))); };
  useFocusEffect(useCallback(() => { if (on) load(); }, [on]));      // also when they come back from RAJI settings: what was switched on there counts at once
  useEffect(() => { if (!live) return; const i = setInterval(() => setSec(s => s + 1), 1000); return () => clearInterval(i); }, [live]);
  const orb = useSwitch('rajiOrb'), loop = useSwitch('loopLook'), mo = useMotion('both.raji_orb_breath');
  const quiet = () => { turn.current++; Speech.stop(); setSpeaking(false); setBusy(false); };
  const end = () => { quiet(); setLive(false); setOffline(false); };
  useEffect(() => { const a = AppState.addEventListener('change', s => { if (s === 'background') end(); }); return () => { a.remove(); turn.current++; Speech.stop(); }; }, []);      // a real call or another app takes over: the talk ends
  const lang = speakLang(mine?.lang, useShownLang()); const keep = mine?.saveVoiceTranscripts === true;
  const save = (body: object) => call<Mine>('PUT', '/rji/settings', body).then(m => { setMine(m); return true; }).catch(e => { setErr(e?.message ?? $t('app.screens.RajiTalk.notsaved', 'Not saved. Please try again.')); return false; });
  const ask = async (text: string, before = lines) => {
    if (saysBye(text)) { end(); return; }
    const me = ++turn.current; last.current = text; setBusy(true); setOffline(false); setErr(null); setLines([...before, { from: 'user', text }]);
    try {
      const r = await call<{ conversationId: string | null; talkSecondsLeft?: number | null; reply: { text: string; confirm?: Ask } }>('POST', '/rji/chat', { text, talk: true, ...(keep ? { conversationId: cid.current } : { temporary: true, turns: tempTurns(before) }) }, 60000);
      if (me !== turn.current) return; if (keep) cid.current = r.conversationId; setLeft(r.talkSecondsLeft ?? null); if (r.reply.confirm) { setCheck(r.reply.confirm); setWhen(r.reply.confirm.when ?? ''); }
      setLines([...before, { from: 'user', text }, { from: 'rji', text: r.reply.text }]); setBusy(false);
      if (mine?.switches.voiceReplies === false) return;
      said.current = r.reply.text; cut.current = false; setSpeaking(true); const done = () => { if (me === turn.current) setSpeaking(false); };
      Speech.speak(r.reply.text, { language: lang, rate: mine?.speechRate ?? 1, onDone: done, onStopped: done, onError: done });
    } catch (e: any) { if (me !== turn.current) return; setBusy(false); setLines(before); if (e?.status) setErr(e.message); if (!e?.status || e.status >= 500) setOffline(true); } };      // no answer came: the question is kept for Try again
  // Nothing is saved until this tap: the same routes as everywhere else (memory, reminders).
  const yes = () => { const k = check; if (!k) return; const w = when.trim();
    (k.do === 'remember' ? call('POST', '/rji/memory', { text: k.text, by: 'talk' })  : call('POST', '/rji/reminders', { text: k.text, when: w || null, trigger: k.trigger ?? 'at' }))
      .then(() => { setCheck(null); setErr(null); setLines(l => [...l, { from: 'rji', text: $t('app.screens.RajiTalk.saved', 'Saved.') }]); }).catch(e => setErr(e?.message ?? $t('app.screens.RajiTalk.notsaved', 'Not saved. Please try again.'))); };
  const state = talkState({ live, muted: muted || !!check, busy, speaking, offline });
  // Speaking over RAJI: the phone hears RAJI too, so RAJI's own words are taken out first (lib/rajiTalk.ts). RAJI stops at the first words that are the person's.
  const halt = (t: string) => { if (!speaking || !heardOver(t, said.current)) return; cut.current = true; turn.current++; Speech.stop(); setSpeaking(false); };
  const heard = (t: string) => { if (!over) { ask(t); return; } const echo = said.current && (speaking || cut.current); const x = echo ? heardOver(t, said.current) : t; if (speaking && x) halt(t); cut.current = false; const q = x ? afterHalt(x) : ''; if (q) ask(q); };
  const cannot = (why: Deaf) => { end(); helpHear(why, lang).then(ok => { if (ok) start(); }); };      // this phone lacks the language: the talk ends and says so, it never just listens on
  useHearMe(live && (micOpen(state) || (over && state === 'speaking')), lang, heard, over ? halt : undefined, cannot);
  const start = async () => { setErr(null); const S2 = require('expo-speech-recognition').ExpoSpeechRecognitionModule;
    if (!(await permitted(S2).catch(() => false))) { helpHear('microphone', lang); return; }
    cid.current = null; setLines([]); setSec(0); setMuted(false); setLive(true); };
  const title = $t('app.screens.RajiTalk.title', 'Talk to RAJI');
  if (!on) return <Screen><Header title={title} /><OffNote text={$t('app.screens.RjiAi.off', 'RAJI is not available right now.')} of={['rji', 'rjiChat', 'rjiVoice', 'rajiTalk']} /></Screen>;
  const blocked = mine && (mine.switches.voice === false || mine.switches.microphone !== true);
  const says = { ended: $t('app.screens.RajiTalk.ended', 'Ready when you are'), muted: $t('app.screens.RajiTalk.muted', 'Your microphone is off'), thinking: $t('app.screens.RajiTalk.thinking', 'RAJI is thinking…'), speaking: over ? $t('app.screens.RajiTalk.speaking_over', 'RAJI is speaking. Just talk, and it stops.') : $t('app.screens.RajiTalk.speaking', 'RAJI is speaking'),
    listening: $t('app.screens.RajiTalk.listening', 'Listening. Speak now.'), offline: err ? $t('app.screens.RajiTalk.kept_here', 'RAJI didn’t answer. Your talk is still here.') : $t('app.screens.RajiTalk.offline', 'No connection. Your talk is still here.') }[state];
  return <Screen>
    <Header title={title} sub={$t('app.screens.RajiTalk.sub', 'RAJI is an automated assistant. No sound is sent or kept.')} />
    <Card><View accessibilityLiveRegion="polite" style={{ alignItems: 'center', paddingVertical: S.lg }}>
      {orb && can && !!mine && !blocked ? <><OrbLook state={state} line={state === 'speaking' ? said.current : ''} tap={() => { if (state === 'ended') void start(); else if (state === 'speaking' || state === 'thinking') quiet(); }} /><Text style={[T.small, { color: soft }]}>{live ? clock(sec) : ''}</Text></> : loop ? <Fx on={mo && (state === 'listening' || state === 'speaking')} kind="float" loop><BrandRing size={120} line={C.violet} /></Fx> : <View style={{ width: 96, height: 96, borderRadius: 48, backgroundColor: accent, borderWidth: state === 'listening' || state === 'speaking' ? 6 : 0, borderColor: C.line, alignItems: 'center', justifyContent: 'center' }}><Text style={{ color: inkOn(accent), fontSize: vfs(22), fontWeight: '800' }}>{live ? clock(sec) : 'RAJI'}</Text></View>}
      {state === 'thinking' ? <View style={{ marginTop: S.md }}><RajiWait first={says} color={ink} /></View> : <Text style={[T.body, { color: ink, marginTop: S.md, textAlign: 'center' }]}>{says}</Text>}</View>
      {!can ? <Text style={[T.small, { color: soft }]}>{$t('app.screens.RajiTalk.cannot', 'This device cannot turn speech into words by itself. You can still type to RAJI.')}</Text>
        : blocked ? <Text style={[T.small, { color: soft, textAlign: 'center' }]}>{$t('app.screens.RajiTalk.allow_why', 'RAJI listens only while this page is open and you are talking. You can switch it off again in RAJI settings.')}</Text> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.md }}>
        {!live ? (!can ? <Btn kind="ghost" title={$t('app.screens.RajiTalk.type', 'Type instead')} onPress={() => navigation.navigate('RajiAsk')} style={{ flex: 1 }} /> : !mine ? (err ? <Btn title={$t('app.screens.RajiTalk.retry', 'Try again')} onPress={load} style={{ flex: 1 }} /> : null)
          : blocked ? <Btn title={$t('app.screens.RajiTalk.allow', 'Let RAJI listen and start')} onPress={() => save({ switches: { voice: true, microphone: true } }).then(ok => { if (ok) start(); })} style={{ flex: 1 }} />
          : <Btn title={$t('app.screens.RajiTalk.start', 'Start talking')} onPress={start} style={{ flex: 1 }} />) : <>
          {state === 'speaking' || state === 'thinking' ? <Btn kind="ghost" title={$t('app.screens.RajiTalk.interrupt', 'Let me speak')} onPress={quiet} /> : null}
          {state === 'offline' ? <Btn title={$t('app.screens.RajiTalk.retry', 'Try again')} onPress={() => ask(last.current)} /> : null}
          <Btn kind="ghost" title={muted ? $t('app.screens.RajiTalk.unmute', 'Microphone on') : $t('app.screens.RajiTalk.mute', 'Microphone off')} onPress={() => setMuted(!muted)} />
          <Btn kind="danger" title={$t('app.screens.RajiTalk.end', 'End')} onPress={end} /></>}</View>
      {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.pink, marginTop: 8 }]}>{err}</Text> : null}{err && !mine && !can ? <Btn small kind="ghost" title={$t('app.components.UI.try_again', 'Try again')} onPress={load} style={{ marginTop: 8, alignSelf: 'flex-start' }} /> : null}
      {can && mine && !live ? <SpeakLang lang={lang} onPick={code => save({ lang: code })} /> : null}</Card>
    {check ? <Card><Text style={[T.body, { color: ink, fontWeight: '800' }]}>{$t('app.screens.RajiTalk.check', 'Please check')}</Text>
      <Field label={check.do === 'remind' ? $t('app.screens.RajiTalk.reminder', 'Reminder') : $t('app.screens.RajiTalk.remember', 'Remember')} value={check.text} onChangeText={t => setCheck({ ...check, text: t })} maxLength={300} />
      {check.do === 'remind' ? <><Field label={$t('app.screens.RajiTalk.when', 'When, for example: at 9 pm')} value={when} onChangeText={setWhen} maxLength={60} />
        <ToggleRow label={$t('app.screens.RajiTalk.daily', 'Every day')} value={check.trigger === 'daily'} onChange={v => setCheck({ ...check, trigger: v ? 'daily' : 'at' })} />
        <ToggleRow label={$t('app.screens.RajiTalk.weekly', 'Every week')} value={check.trigger === 'weekly'} onChange={v => setCheck({ ...check, trigger: v ? 'weekly' : 'at' })} />
        {check.dueAt && when === (check.when ?? '') ? <Text style={[T.small, { color: soft }]}>{dateTime(check.dueAt)}</Text> : null}</> : null}
      <Text style={[T.small, { color: soft }]}>{$t('app.screens.RajiTalk.nothing', 'Nothing is saved until you say yes.')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}><Btn title={$t('app.screens.RajiTalk.yes', 'Yes, save it')} disabled={!check.text.trim()} onPress={yes} style={{ flex: 1 }} /><Btn kind="ghost" title={$t('app.screens.RajiTalk.no', 'No')} onPress={() => setCheck(null)} /></View></Card> : null}
    {lines.length ? <Card>{lines.slice(-8).map((l, i) => <Text key={i} style={[T.body, { color: l.from === 'user' ? soft : ink, marginBottom: 6 }]}>{l.from === 'user' ? $t('app.screens.RajiTalk.you', 'You') : 'RAJI'}: {l.text}</Text>)}</Card> : null}
    <RajiScreen lang={lang} rate={mine?.speechRate ?? 1} speak={mine?.switches.voiceReplies !== false} />
    {left !== null && left < 120 && live ? <Text style={[T.small, { color: soft }]}>{$t('app.screens.RajiTalk.left', 'About {n} seconds of talking left today.').replace('{n}', String(left))}</Text> : null}
    <Text style={[T.small, { color: soft }]}>{keep ? $t('app.screens.RajiTalk.kept', 'The words of this talk are kept in your RAJI history. You can turn that off in RAJI settings, Voice.') : $t('app.screens.RajiTalk.notkept', 'The words of this talk are not saved.')}</Text>
    <Care />
  </Screen>;
}
