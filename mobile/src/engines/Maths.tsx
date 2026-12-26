// Maths, step by step (features.mathSteps, OFF; owner yes 26 Dec 2026): the phone works the problem out itself (maths.ts) and shows it like a good teacher on lined paper: one line at a time, each with its reason.
// It asks for the child's own answer before it shows the last line (the admin decides), and gives another problem of the same kind to practise. No outside service, no guessing.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Animated, Pressable, Text, TextInput, View } from 'react-native';
import { online } from '../lib/api';
import { buzz } from '../lib/comfort';
import { t as $t } from '../lib/config';
import { pickMedia } from '../lib/media';
import { useReduceMotion } from '../lib/motion';
import { Btn, Card, Chip, Field } from '../components/UI';
import { Icon } from '../components/Icon';
import { Head, line, Note, Page, useDo, wrap } from '../ideas/kit';
import { DUR, EASE } from '../theme/motionTokens';
import { C, S, T, vfs } from '../theme/tokens';
import { useChoice, useMost } from './choice';
import { useKept } from './keep';
import { another, right, solve, type Solved } from './mathsRules';
import { faultWords, whyWords } from './mathWords';
import { sendPhoto } from './sendPhoto';

const K = 'app.engines.Maths.', KEYS = ['x', 'y', '+', '−', '×', '÷', '=', '(', ')', '²', '√', '/', '%'], RULE = 34;
const SAMPLES = ['3x + 5 = 20', '1/2 + 1/3', 'x² − 5x + 6 = 0', '15% of 240', 'x + y = 10, x − y = 2', 'LCM of 12, 18'];
const day = () => Math.floor((Date.now() + 5.5 * 3_600_000) / 86_400_000);
type Kept = { day: number; n: number; last: string[] };
const read = (r: any): Kept => ({ day: Number(r?.day) || 0, n: Number(r?.n) || 0, last: (Array.isArray(r?.last) ? r.last : []).filter((x: any) => typeof x === 'string').slice(0, 10) });

/** One written line. It comes up softly; its number sits in the margin. */
function Line({ n, show, calc, why, last }: { n: number; show: string; calc?: string; why: string; last?: boolean }) {
  const a = useRef(new Animated.Value(0)).current, rm = useReduceMotion(); useEffect(() => { if (rm) a.setValue(1); else Animated.timing(a, { toValue: 1, duration: DUR.settle, easing: EASE.out, useNativeDriver: true }).start(); }, [a, rm]);
  return <Animated.View accessible accessibilityLabel={`${$t(K + 'step', 'Step {n}').replace('{n}', String(n))}. ${show}. ${calc ?? ''} ${why}`} style={{ flexDirection: 'row', opacity: a, transform: [{ translateY: a.interpolate({ inputRange: [0, 1], outputRange: [10, 0] }) }], paddingVertical: 6 }}>
    <View style={{ width: 34, alignItems: 'center', paddingTop: 5 }}><View style={{ width: 22, height: 22, borderRadius: 11, alignItems: 'center', justifyContent: 'center', backgroundColor: last ? '#1F8A5B' : '#C8403A' }}><Text allowFontScaling={false} style={{ color: '#fff', fontWeight: '800', fontSize: 12 }}>{n}</Text></View></View>
    <View style={{ flex: 1, minWidth: 0, paddingLeft: 12 }}><Text style={{ color: '#1C2A52', fontSize: vfs(20), lineHeight: vfs(28), fontWeight: '700' }}>{show}</Text>{calc ? <Text style={{ color: '#41507F', fontSize: vfs(15), marginTop: 1 }}>{calc}</Text> : null}<Text style={{ color: '#5A6076', fontSize: vfs(14), marginTop: 2 }}>{why}</Text></View></Animated.View>;
}
/** The page of a school book: light lines and a red margin, whatever the theme. */
function Paper({ children }: { children: React.ReactNode }) {
  const [h, setH] = useState(0); return <View onLayout={e => setH(e.nativeEvent.layout.height)} style={{ backgroundColor: '#FFFDF6', borderRadius: 18, overflow: 'hidden', borderWidth: 1, borderColor: '#E9E2CF', paddingVertical: 12, paddingRight: 12 }}>
    <View pointerEvents="none" style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0 }}>{Array.from({ length: Math.floor(h / RULE) }, (_, i) => <View key={i} style={{ position: 'absolute', left: 0, right: 0, top: (i + 1) * RULE, height: 1, backgroundColor: '#DCE6F2' }} />)}<View style={{ position: 'absolute', left: 36, top: 0, bottom: 0, width: 1.5, backgroundColor: '#EFB7B1' }} /></View>{children}</View>;
}

export function MathSteps({ route }: any) {
  const [text, setText] = useState<string>(typeof route?.params?.ask === 'string' ? route.params.ask.slice(0, 160) : ''), [got, setGot] = useState<Solved | null>(null), [no, setNo] = useState(''), [open, setOpen] = useState(0), [mine, setMine] = useState(''), [said, setSaid] = useState<'right' | 'not' | null>(null), [lines, setLines] = useState<string[]>([]);
  const upTo = useMost('mathsClass', 10), most = useMost('mathsDay', 30), tryFirst = useChoice('mathsTry', true), photos = useMost('mathsPhotos', 10) > 0; const [kept, keep] = useKept<Kept>('maths', { day: 0, n: 0, last: [] }, read), { run, busy, toast } = useDo(), box = useRef<React.ElementRef<typeof TextInput>>(null), at = useRef({ start: 0, end: 0 });
  const used = kept.day === day() ? kept.n : 0, all = got ? got.steps.length : 0, done = !!got && open >= all, tried = said !== null;
  const go = (q = text) => { const ask = q.trim(); setText(ask); setLines([]); setSaid(null); setMine(''); setOpen(0); setGot(null); setNo(''); const s = solve(ask, upTo); if ('fault' in s) return setNo(faultWords(s.fault, s.from)); if (used >= most) return setNo($t(K + 'enough', 'That was enough for today. Tomorrow we go on.')); buzz(); setGot(s); setOpen(tryFirst ? 0 : 1); keep(k => ({ day: day(), n: (k.day === day() ? k.n : 0) + 1, last: [ask, ...k.last.filter(x => x !== ask)].slice(0, 10) })); };
  useEffect(() => { if (text) go(text); }, []);
  const key = (k: string) => { buzz(); const { start, end } = at.current, a = Math.min(start, text.length), b = Math.min(Math.max(start, end), text.length); setText(`${text.slice(0, a)}${k}${text.slice(b)}`.slice(0, 160)); at.current = { start: a + k.length, end: a + k.length }; box.current?.focus(); };
  const photo = (from: 'camera' | 'gallery') => run(async () => { const m = await pickMedia(from, 'images'); return m ? (await sendPhoto<{ lines: string[] }>('/me/maths/photo', m.uri)).lines : null; }, undefined, l => { if (!l) return; if (!l.length) return setNo($t(K + 'no_words', 'I found no problem on this photo. Take it from nearer, with good light, or type it.')); setNo(''); setGot(null); setLines(l); });
  const check = () => { if (!got || !mine.trim()) return; const ok = right(got, mine); setSaid(ok ? 'right' : 'not'); buzz(); if (ok) setOpen(all); };
  const more = useMemo(() => (got && done ? () => { const q = another(got.ask, Math.random, upTo); if (q) go(q); else setNo($t(K + 'no_more', 'I found no other one of this kind.')); } : null), [got, done, upTo, used]);
  return <Page title={$t(K + 'title', 'Maths, step by step')} sub={$t(K + 'sub', 'Every line with its reason')} toast={toast}>
    <Card style={{ gap: S.sm }}>
      <TextInput ref={box} accessibilityLabel={$t(K + 'ask', 'Your problem')} value={text} onChangeText={v => setText(v.slice(0, 160))} onSelectionChange={e => { at.current = e.nativeEvent.selection; }} placeholder={$t(K + 'hint', 'For example 3x + 5 = 20')} placeholderTextColor={C.inkSoft} multiline autoCapitalize="none" autoCorrect={false} style={{ minHeight: 60, borderRadius: 16, borderWidth: 1.5, borderColor: C.line, paddingHorizontal: 14, paddingVertical: 12, fontSize: vfs(21), fontWeight: '700', color: C.ink, backgroundColor: C.surface }} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{KEYS.map(k => <Pressable key={k} accessibilityRole="button" accessibilityLabel={k} onPress={() => key(k)} style={{ minWidth: 44, height: 44, borderRadius: 12, paddingHorizontal: 10, alignItems: 'center', justifyContent: 'center', backgroundColor: C.violetSoft }}><Text style={{ fontSize: vfs(18), fontWeight: '700', color: C.violet }}>{k}</Text></Pressable>)}</View>
      <View style={wrap}><Btn icon="bulb" title={$t(K + 'go', 'Work it out')} disabled={!text.trim()} onPress={() => go()} />{photos && online() ? <><Btn small kind="ghost" icon="camera" title={$t(K + 'photo', 'From the book')} disabled={busy} onPress={() => photo('camera')} /><Btn small kind="ghost" icon="image" title={$t(K + 'gallery', 'From a photo')} disabled={busy} onPress={() => photo('gallery')} /></> : null}</View>
      {busy ? <Note>{$t(K + 'reading', 'Reading the photo…')}</Note> : null}{no ? <Text accessibilityRole="alert" style={T.body}>{no}</Text> : null}
      {lines.length ? <View style={{ gap: S.sm }}><Note>{$t(K + 'which', 'Which one? Tap it, then correct it if a sign was read wrong.')}</Note><View style={wrap}>{lines.map((l, i) => <Chip key={i} label={l} onPress={() => { setText(l); setLines([]); box.current?.focus(); }} />)}</View></View> : null}</Card>
    {!got && !lines.length ? <Card style={{ gap: S.sm }}><Head>{kept.last.length ? $t(K + 'before', 'Your last ones') : $t(K + 'try', 'Try one')}</Head><View style={wrap}>{(kept.last.length ? kept.last : SAMPLES.filter(x => !('fault' in solve(x, upTo)))).map(x => <Chip key={x} label={x} onPress={() => go(x)} />)}</View></Card> : null}
    {got ? <Paper>
      <Text style={{ color: '#1C2A52', fontSize: vfs(23), lineHeight: vfs(34), fontWeight: '800', paddingLeft: 46, paddingBottom: 4 }}>{got.ask}</Text>
      {got.steps.slice(0, open).map((s, i) => <Line key={i} n={i + 1} show={s.show} calc={s.calc} why={whyWords(s.why)} last={i === all - 1} />)}
      {done ? <View accessibilityLiveRegion="polite" style={{ marginLeft: 46, marginTop: 6, gap: 3 }}><View style={[line, { flexWrap: 'wrap' }]}><Icon name="check" size={20} color="#1F8A5B" /><Text style={{ color: '#156343', fontSize: vfs(22), fontWeight: '800' }}>{got.end === 'none' ? $t(K + 'none', 'There is no answer') : got.end === 'any' ? $t(K + 'any', 'Every number fits') : got.answer}</Text></View>{got.about ? <Text style={{ color: '#41507F', fontSize: vfs(15) }}>{got.about}</Text> : null}{got.check ? <Text style={{ color: '#5A6076', fontSize: vfs(14) }}>{$t(K + 'check', 'Check:')} {got.check}</Text> : null}</View> : null}</Paper> : null}
    {got && !done ? <Card style={{ gap: S.sm }}>
      {tryFirst ? <><Head>{$t(K + 'yours', 'What do you get?')}</Head><Field accessibilityLabel={$t(K + 'yours', 'What do you get?')} value={mine} onChangeText={v => { setMine(v.slice(0, 60)); setSaid(null); }} onSubmitEditing={check} autoCapitalize="none" placeholder={got.values[0]?.s ? `${got.values[0].s} = …` : '…'} /></> : null}
      {said === 'not' ? <Text accessibilityRole="alert" style={T.body}>{$t(K + 'not_yet', 'Not yet. Look at the next step and try again.')}</Text> : null}
      <View style={wrap}>{tryFirst ? <Btn small icon="check" title={$t(K + 'is_it', 'Is it right?')} disabled={!mine.trim()} onPress={check} /> : null}<Btn small kind={tryFirst ? 'ghost' : 'prism'} icon="chevron" title={open ? $t(K + 'next', 'Next step') : $t(K + 'first', 'Show the first step')} onPress={() => { buzz(); setOpen(n => n + 1); }} />{!tryFirst || tried ? <Btn small kind="ghost" title={$t(K + 'all', 'Show all')} onPress={() => setOpen(all)} /> : null}</View></Card> : null}
    {got && done ? <Card style={{ gap: S.sm }}>{said === 'right' ? <Text accessibilityRole="alert" style={[T.h3, { color: C.ink }]}>{$t(K + 'yes', 'Right! Well done.')}</Text> : null}<View style={wrap}>{more && got.end === 'one' ? <Btn small icon="wand" title={$t(K + 'more', 'One more like this')} onPress={more} /> : null}<Btn small kind="ghost" title={$t(K + 'new', 'A new problem')} onPress={() => { setGot(null); setText(''); setNo(''); box.current?.focus(); }} /></View></Card> : null}
    <Note>{$t(K + 'own', 'Worked out on this phone. Today {n} of {m}.').replace('{n}', String(used)).replace('{m}', String(most))}</Note>
  </Page>;
}
