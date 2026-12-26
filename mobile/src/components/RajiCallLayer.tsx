// RAJI on a call (owner 15 Dec): ask, the other person's yes or no, the sign both see, translated captions, the summary, Stop.
// Shown only with raji01 + rji + rjiOnCall on, or with callCaptions on (captions without RAJI, the same yes of both). Each phone turns only its own person's speech into words, on the phone; no sound is sent.
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useRef, useState } from 'react';
import { Platform, Pressable, StyleSheet, Text, View } from 'react-native';
import { t as $t, useShownLang, useSwitch } from '../lib/config';
import { call, useSession } from '../lib/api';
import { onEvent } from '../lib/realtime';
import { liveSheet } from '../theme/liveSheet';
import { canOnPhone } from '../lib/phoneTranscript';
import { deafOf, type Deaf } from '../lib/speechLang';
import { addHeard, callReads, lineOf, listens, onlyCaptions, view, type Heard, type RajiCallState, type Summary } from '../lib/rajiCall';

export function RajiCallLayer({ callId, live, muted = false, name = '', top = 124, right = 12 }: { callId: string | null; live: boolean; muted?: boolean; name?: string; top?: number; right?: number }) {
  const me = useSession(x => x.activeId) ?? '';
  const a = useSwitch('raji01'), b = useSwitch('rji'), c = useSwitch('rjiOnCall'), tr = useSwitch('rjiCallTranslate'), sm = useSwitch('rjiCallSummary');
  const cap = useSwitch('callCaptions'), raji = a && b && c, lang = `${useShownLang()}-IN`;
  const shown = (raji || cap) && live && !!callId;
  const [can, setCan] = useState(false); useEffect(() => { let on = true; setCan(false); if (shown && callReads(Platform.OS, Platform.Version)) canOnPhone(lang).then(x => { if (on) setCan(x); }); return () => { on = false; }; }, [shown, lang]);
  const [mine, setMine] = useState(0), [quiet, setQuiet] = useState(false);
  const [s, setS] = useState<RajiCallState | null>(null); const [heard, setHeard] = useState<Heard[]>([]); const [sum, setSum] = useState<Summary | null>(null); const [err, setErr] = useState('');
  const run = (p: Promise<any>) => { setErr(''); p.then(x => x && 'callId' in x ? setS(x) : null).catch(e => setErr(e?.message ?? $t('app.raji.call.fail', 'That did not work.'))); };
  useEffect(() => {
    if (!shown) { setS(null); setHeard([]); return; }
    call<RajiCallState>('GET', `/rji/call/${callId}`).then(setS).catch(() => setS(null));
    const off = onEvent('rjiCall', (e: any) => {
      if (e?.callId !== callId) return;
      if (e.kind === 'words') { if (e.who !== me) setHeard(h => addHeard(h, e)); return; }
      if (e.kind === 'summary') { setSum(e); return; }
      setS({ callId: e.callId, on: e.on, askedBy: e.askedBy, yes: e.yes ?? [], parts: e.parts ?? [], sign: e.sign, words: e.words ?? 0, noWords: e.noWords ?? [] });
      if (!e.on) setHeard([]);
    });
    return () => { off(); };
  }, [shown, callId, me]);
  const hears = shown && listens(s, can, muted);      // muted: not one word leaves the phone
  useEffect(() => { setMine(0); setQuiet(false); }, [s?.on, callId]);
  useEffect(() => { if (!hears || mine) { setQuiet(false); return; } const t = setTimeout(() => setQuiet(true), 45_000); return () => clearTimeout(t); }, [hears, mine]);
  useHearMe(hears, lang, text => { setMine(n => n + 1); call('POST', `/rji/call/${callId}/words`, { text, lang: lang.split('-')[0] }).catch(() => {}); });
  if (!shown || !s) return null;
  const v = view(s, me), who = name || $t('app.raji.call.they', 'They'), capsOnly = onlyCaptions(s.parts), no = s.noWords ?? [];
  const parts = [...(tr ? ['translate'] : []), ...(sm ? ['summary'] : []), ...(cap ? ['captions'] : [])];
  return (<View pointerEvents="box-none" style={[st.wrap, { top, right }]}>
    {v === 'on' ? <View accessibilityRole="alert" style={st.sign}><Text style={st.signText}>{capsOnly ? $t('app.raji.call.cap_sign', 'Captions are on. Both of you said yes. Nothing is kept.') : $t('app.raji.call.sign', 'RAJI is on this call. Both of you said yes. No sound is kept.')}</Text>
      {no.includes(me) ? <Text style={st.note}>{$t('app.raji.call.cant_me', "This phone can't read speech during a call, so your words aren't shown.")}</Text> : quiet ? <Text style={st.note}>{$t('app.raji.call.quiet', "No words from you yet. Some phones can't read speech during a call.")}</Text> : null}
      {no.some(x => x !== me) ? <Text style={st.note}>{$t('app.raji.call.cant_they', "{name}: their phone can't read speech during a call, so no captions of them.").replace('{name}', who)}</Text> : null}
      <Pressable hitSlop={{ top: 13, bottom: 13, left: 12, right: 12 }} accessibilityRole="button" onPress={() => run(call('POST', `/rji/call/${callId}/stop`))} style={st.stop}><Text style={st.stopText}>{capsOnly ? $t('app.raji.call.cap_stop', 'Stop captions') : $t('app.raji.call.stop', 'Stop RAJI')}</Text></Pressable></View> : null}
    {v === 'on' && heard.length ? <View style={st.caps}>{heard.map((h, i) => <Text key={i} style={st.cap}>{lineOf(h)}</Text>)}</View> : null}
    {v === 'on' && s.parts.includes('summary') ? <Pressable hitSlop={{ top: 6, bottom: 6, left: 12, right: 12 }} accessibilityRole="button" onPress={() => call<Summary>('POST', `/rji/call/${callId}/summary`).then(setSum).catch(e => setErr(e?.message ?? ''))} style={st.chip}><Text style={st.chipText}>{$t('app.raji.call.summary', 'Make the summary')}</Text></Pressable> : null}
    {v === 'ask' && cap ? <Pressable hitSlop={{ top: 6, bottom: 6, left: 12, right: 12 }} accessibilityRole="button" onPress={() => run(call('POST', `/rji/call/${callId}/ask`, { parts: ['captions'], canHear: can }))} style={st.chip}><Text style={st.chipText}>{$t('app.raji.call.cap_ask', 'Ask for captions')}</Text></Pressable> : null}
    {v === 'ask' && raji ? <Pressable hitSlop={{ top: 6, bottom: 6, left: 12, right: 12 }} accessibilityRole="button" onPress={() => run(call('POST', `/rji/call/${callId}/ask`, { parts, canHear: can }))} style={st.chip}><Text style={st.chipText}>{$t('app.raji.call.ask', 'Ask to add RAJI')}</Text></Pressable> : null}
    {v === 'waiting' ? <View style={st.chip}><Text style={st.chipText}>{$t('app.raji.call.waiting', 'Waiting for their yes…')}</Text></View> : null}
    {v === 'question' ? <View style={st.sign}><Text style={st.signText}>{capsOnly ? $t('app.raji.call.cap_question', '{name} asks for captions. What each of you says is shown to the other as words. Nothing is kept.').replace('{name}', who) : $t('app.raji.call.question', 'They want RAJI on this call to help with {parts}. RAJI joins only if you say yes too.').replace('{parts}', s.parts.map(p => p === 'captions' ? $t('app.raji.call.p_captions', 'captions') : p === 'translate' ? $t('app.raji.call.p_translate', 'translation') : $t('app.raji.call.p_summary', 'a summary')).join(' + ') || $t('app.raji.call.p_none', 'the call'))}</Text>
      <View style={{ flexDirection: 'row', gap: 8, marginTop: 6 }}>
        <Pressable hitSlop={{ top: 6, bottom: 6, left: 4, right: 4 }} accessibilityRole="button" onPress={() => run(call('POST', `/rji/call/${callId}/answer`, { yes: true, canHear: can }))} style={st.chip}><Text style={st.chipText}>{$t('app.raji.call.yes', 'Yes')}</Text></Pressable>
        <Pressable hitSlop={{ top: 6, bottom: 6, left: 4, right: 4 }} accessibilityRole="button" onPress={() => run(call('POST', `/rji/call/${callId}/answer`, { yes: false }))} style={st.chip}><Text style={st.chipText}>{$t('app.raji.call.no', 'No')}</Text></Pressable></View></View> : null}
    {sum ? <View style={st.sign}>{sum.points.length || sum.todos.length ? <>
      {sum.points.map((p, i) => <Text key={'p' + i} style={st.signText}>• {p}</Text>)}
      {sum.todos.map((t, i) => <Text key={'t' + i} style={st.signText}>☐ {t.text}</Text>)}</> : <Text style={st.signText}>{$t('app.raji.call.nosum', 'Not enough was said for a summary.')}</Text>}
      <Pressable hitSlop={{ top: 13, bottom: 13, left: 12, right: 12 }} accessibilityRole="button" onPress={() => setSum(null)}><Text style={st.stopText}>{$t('app.raji.call.close', 'Close')}</Text></Pressable></View> : null}
    {err ? <Text style={st.cap}>{err}</Text> : null}
  </View>);
}

/** My own speech to words, on this phone only (requiresOnDeviceRecognition). Off on the web and when the phone can't. */
export function useHearMe(go: boolean, lang: string, send: (t: string) => void, part?: (t: string) => void, deaf?: (why: Deaf) => void) {      // part: the words so far, while the person is still speaking; deaf: the phone can't hear and has stopped (lib/hearHelp)
  const cb = useRef(send); cb.current = send; const pb = useRef(part); pb.current = part; const db = useRef(deaf); db.current = deaf; const live = !!part;
  useEffect(() => {
    if (!go || Platform.OS === 'web') return;
    let S: any; let stopped = false; let again: any = null; const subs: any[] = [];
    try { S = require('expo-speech-recognition').ExpoSpeechRecognitionModule; } catch { return; }
    if (!S?.supportsOnDeviceRecognition?.()) return;
    const start = () => { if (!stopped) try { S.start({ lang, interimResults: live, continuous: true, requiresOnDeviceRecognition: true, addsPunctuation: true, ...(live ? { iosVoiceProcessingEnabled: true } : {}) }); } catch {} };
    subs.push(S.addListener('result', (e: any) => { const t = String(e?.results?.[0]?.transcript ?? '').trim(); if (e?.isFinal && t) cb.current(t); else if (t) pb.current?.(t); }));
    subs.push(S.addListener('end', () => { if (!stopped) again = setTimeout(start, 600); }));
    subs.push(S.addListener('error', (e: any) => { const why = deafOf(e?.error); if (why && !stopped) { stopped = true; db.current?.(why); } }));
    start();
    return () => { stopped = true; if (again) clearTimeout(again); subs.forEach(x => { try { x.remove(); } catch {} }); try { S.abort(); } catch {} };
  }, [go, lang, live]);
}

const st = liveSheet(() => StyleSheet.create({
  wrap: { position: 'absolute', left: 12, right: 12, alignItems: 'center', gap: 6 },
  sign: { backgroundColor: 'rgba(20,16,40,0.86)', borderRadius: 14, paddingVertical: vsp(8), paddingHorizontal: vsp(12), maxWidth: 520 },
  signText: { color: '#fff', fontSize: vfs(13), fontWeight: '600' }, note: { color: '#FFE3B0', fontSize: vfs(13), marginTop: 4 },
  stop: { marginTop: 6, alignSelf: 'flex-start' }, stopText: { color: '#FFB4B4', fontSize: vfs(13), fontWeight: '700' },
  caps: { backgroundColor: 'rgba(0,0,0,0.6)', borderRadius: 12, padding: vsp(8), maxWidth: 520 }, cap: { color: '#fff', fontSize: vfs(15) },
  chip: { backgroundColor: 'rgba(124,92,255,0.92)', borderRadius: 18, paddingVertical: vsp(7), paddingHorizontal: vsp(14) }, chipText: { color: '#fff', fontWeight: '700', fontSize: vfs(13) },
}));
