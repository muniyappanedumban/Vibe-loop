// The person's script over the camera (lib/prompter.ts; features.cameraScript, OFF). Mounted by MakeCamera in video mode. It starts with the recording,
// stops with it, and a touch on the words pauses. Words and choices stay on this phone, for this account only.
import { vfs, vsp } from '../theme/tokens';
import AsyncStorage from '@react-native-async-storage/async-storage';
import React, { useEffect, useRef, useState } from 'react';
import { call } from '../lib/api';
import { Animated, Easing, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { t as $t, useSwitch } from '../lib/config';
import { useSession } from '../lib/api';
import { MoModal, useReduceMotion } from '../lib/motion';
import { lineStep, LOOK, lookOf, msLeft, overBy, SCRIPT_MAX, secondsFor, SIZES, SPEEDS, step, type ScriptLook } from '../lib/prompter';
import { liveSheet } from '../theme/liveSheet';
import { C, S, T } from '../theme/tokens';
import { Icon } from './Icon';
import { Btn } from './UI';

type Saved = { text: string; show: boolean } & ScriptLook;
const lineOf = (size: number) => Math.round(size * 1.4);
const NONE: Saved = { text: '', show: true, ...LOOK };
function useScript() {
  const who = useSession(s => s.activeId) ?? ''; const key = `vl.script.${who}`; const [v, setV] = useState<Saved>(NONE); const mine = useRef(key);
  useEffect(() => { mine.current = key; setV(NONE); AsyncStorage.getItem(key).then(r => { if (mine.current !== key || !r) return; const x = JSON.parse(r); setV({ text: typeof x?.text === 'string' ? x.text.slice(0, SCRIPT_MAX) : '', show: x?.show !== false, ...lookOf(x) }); }).catch(() => {}); }, [key]);
  const put = (p: Partial<Saved>) => setV(o => { const n = { ...o, ...p }; (n.text ? AsyncStorage.setItem(key, JSON.stringify(n)) : AsyncStorage.removeItem(key)).catch(() => {}); return n; });
  return [v, put] as const;
}

export function ScriptOnScreen({ recording, secs, top }: { recording: boolean; /** the video length that is picked */ secs: number; top: number }) {
  const on = useSwitch('cameraScript'); const ins = useSafeAreaInsets(); const still = useReduceMotion(); const [v, put] = useScript(); const [edit, setEdit] = useState<string | null>(null); const rjiOn = useSwitch('rji'), scriptOn = useSwitch('rajiScript'); const raji = rjiOn && scriptOn; const [busy, setBusy] = useState(false); const [err, setErr] = useState('');      // RAJI writes lines from the topic typed in the box (rajiScript, OFF)
  const y = useRef(new Animated.Value(0)).current; const at = useRef(0); const [h, setH] = useState(0); const [run, setRun] = useState(false);
  useEffect(() => { const id = y.addListener(e => { at.current = -e.value; }); return () => y.removeListener(id); }, []);
  const home = () => { y.stopAnimation(); y.setValue(0); at.current = 0; };
  useEffect(() => { if (recording) home(); setRun(recording); }, [recording]);      // from the first word with every recording
  useEffect(() => { home(); }, [v.text, v.size]);
  useEffect(() => {
    if (!run || !h) return; const ms = msLeft({ text: v.text, speed: v.speed, height: h, at: at.current }); if (!ms) return setRun(false);
    if (still) { const line = lineOf(v.size), t = setInterval(() => { const n = at.current + line; y.setValue(-Math.min(n, h)); if (n >= h) setRun(false); }, lineStep({ text: v.text, speed: v.speed, height: h, line })); return () => clearInterval(t); }
    const a = Animated.timing(y, { toValue: -h, duration: ms, easing: Easing.linear, useNativeDriver: false }); a.start(r => { if (r.finished) setRun(false); }); return () => a.stop();
  }, [run, h, v.speed, v.size, v.text, still]);
  if (!on) return null;
  const over = overBy(v.text, v.speed, secs); const has = !!v.text.trim();
  const key = (label: string, body: React.ReactNode, go: () => void, off = false) => <Pressable onPress={go} disabled={off} accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ disabled: off }} style={[st.key, off && { opacity: 0.4 }]}>{body}</Pressable>;
  const sheet = edit === null ? null : <MoModal visible transparent animationType="slide" onRequestClose={() => setEdit(null)}><View style={st.dim}><View style={[st.sheet, { backgroundColor: C.surface, paddingBottom: ins.bottom + S.md }]}>
    <Text accessibilityRole="header" style={T.h3}>{$t('app.components.ScriptOnScreen.title', 'Your script')}</Text>
    <Text style={[T.small, { marginVertical: 6 }]}>{$t('app.components.ScriptOnScreen.why', 'The words roll over the camera while you record. Only you see them: they are not in the video and stay on this phone.')}</Text>
    <TextInput value={edit} onChangeText={setEdit} multiline maxLength={SCRIPT_MAX} autoFocus textAlignVertical="top" accessibilityLabel={$t('app.components.ScriptOnScreen.title', 'Your script')} placeholder={$t('app.components.ScriptOnScreen.hint', 'Write or paste what you want to say')} placeholderTextColor={C.inkSoft} style={[st.box, { color: C.ink, borderColor: C.line }]} />
    <Text style={[T.small, { marginVertical: 6 }]}>{edit.trim() ? `${$t('app.components.ScriptOnScreen.takes', 'Takes about')} ${secondsFor(edit, v.speed)} ${$t('app.components.ScriptOnScreen.seconds', 'seconds')}` : ' '}</Text>
    <View style={{ flexDirection: 'row', gap: S.sm }}><Btn small title={$t('app.components.ScriptOnScreen.save', 'Use this script')} onPress={() => { put({ text: edit.trim(), show: true }); setEdit(null); }} /><Btn small kind="ghost" title={$t('app.components.ScriptOnScreen.cancel', 'Cancel')} onPress={() => setEdit(null)} />{raji ? <Btn small kind="ghost" title={busy ? $t('app.components.ScriptOnScreen.writing', 'Writing…') : $t('app.components.ScriptOnScreen.raji', 'RAJI: write from my topic')} disabled={busy || (edit ?? '').trim().length < 3} onPress={() => { setBusy(true); call<{ text: string }>('POST', '/raji/script', { topic: (edit ?? '').trim() }).then(r => setEdit(r.text)).catch(e => setErr(e?.message ?? '')).finally(() => setBusy(false)); }} /> : null}</View>{err ? <Text style={T.small}>{err}</Text> : null}
  </View></View></MoModal>;
  if (!has || !v.show) return <>{recording ? null : <View style={[st.row, { position: 'absolute', top, left: 16 }]}>
    {key($t('app.components.ScriptOnScreen.add', 'Script'), <><Icon name="text" size={18} color="#fff" /><Text style={st.word}>{$t('app.components.ScriptOnScreen.add', 'Script')}</Text></>, () => (has ? put({ show: true }) : setEdit('')))}</View>}{sheet}</>;
  return <View style={{ position: 'absolute', top, left: 16, right: 16 }}>
    <Pressable onPress={() => setRun(r => !r)} accessibilityRole="button" accessibilityLabel={run ? $t('app.components.ScriptOnScreen.pause', 'Pause the words') : $t('app.components.ScriptOnScreen.play', 'Roll the words')} accessibilityHint={v.text.slice(0, 200)} style={st.window}>
      <Animated.View style={{ position: 'absolute', left: 14, right: 14, top: 12, transform: [{ translateY: y }] }} onLayout={e => setH(e.nativeEvent.layout.height)}>
        <Text style={{ color: '#fff', fontSize: v.size, lineHeight: lineOf(v.size), fontWeight: '700' }}>{v.text}</Text></Animated.View>
    </Pressable>
    <View style={[st.row, { marginTop: 8, flexWrap: 'wrap' }]}>
      {key(run ? $t('app.components.ScriptOnScreen.pause', 'Pause the words') : $t('app.components.ScriptOnScreen.play', 'Roll the words'), <Icon name={run ? 'pause' : 'play'} size={20} color="#fff" />, () => setRun(r => !r))}
      {key($t('app.components.ScriptOnScreen.slower', 'Slower'), <Text style={st.word}>{$t('app.components.ScriptOnScreen.slower', 'Slower')}</Text>, () => put({ speed: step(SPEEDS, v.speed, -1) }), v.speed === SPEEDS[0])}
      {key($t('app.components.ScriptOnScreen.faster', 'Faster'), <Text style={st.word}>{$t('app.components.ScriptOnScreen.faster', 'Faster')}</Text>, () => put({ speed: step(SPEEDS, v.speed, 1) }), v.speed === SPEEDS[SPEEDS.length - 1])}
      {recording ? null : <>
        {key($t('app.components.ScriptOnScreen.smaller', 'Smaller letters'), <Text style={[st.word, { fontSize: vfs(13) }]}>A</Text>, () => put({ size: step(SIZES, v.size, -1) }), v.size === SIZES[0])}
        {key($t('app.components.ScriptOnScreen.bigger', 'Bigger letters'), <Text style={[st.word, { fontSize: vfs(20) }]}>A</Text>, () => put({ size: step(SIZES, v.size, 1) }), v.size === SIZES[SIZES.length - 1])}
        {key($t('app.components.ScriptOnScreen.again', 'Back to the first word'), <Icon name="undo" size={18} color="#fff" />, () => { setRun(false); home(); })}
        {key($t('app.components.ScriptOnScreen.change', 'Change the script'), <Text style={st.word}>{$t('app.components.ScriptOnScreen.change_short', 'Change')}</Text>, () => { setRun(false); setEdit(v.text); })}
        {key($t('app.components.ScriptOnScreen.hide', 'Hide the script'), <Icon name="close" size={18} color="#fff" />, () => { setRun(false); put({ show: false }); })}</>}
    </View>
    {over && !recording ? <Text style={st.note}>{$t('app.components.ScriptOnScreen.over', 'At this speed the script is longer than your video by about')} {over} {$t('app.components.ScriptOnScreen.seconds', 'seconds')}.</Text> : null}
    {sheet}
  </View>;
}
const st = liveSheet(() => StyleSheet.create({
  window: { height: 190, borderRadius: 18, overflow: 'hidden', backgroundColor: 'rgba(0,0,0,0.55)' },
  row: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  key: { minWidth: 44, minHeight: 44, paddingHorizontal: vsp(12), borderRadius: 22, backgroundColor: 'rgba(0,0,0,0.55)', flexDirection: 'row', gap: 6, alignItems: 'center', justifyContent: 'center' },
  word: { color: '#fff', fontWeight: '700', fontSize: vfs(14) },
  note: { color: '#fff', fontSize: vfs(12), marginTop: 6, alignSelf: 'flex-start', backgroundColor: 'rgba(0,0,0,0.55)', paddingHorizontal: vsp(10), paddingVertical: vsp(5), borderRadius: 10, overflow: 'hidden' },
  dim: { flex: 1, justifyContent: 'flex-end', backgroundColor: 'rgba(0,0,0,0.5)' },
  sheet: { borderTopLeftRadius: 24, borderTopRightRadius: 24, padding: S.lg },
  box: { minHeight: 150, maxHeight: 260, borderWidth: 1, borderRadius: 14, padding: vsp(12), fontSize: vfs(16), lineHeight: 23 },
}));
