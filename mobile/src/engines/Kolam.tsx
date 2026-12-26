// Kolam maker (features.kolamMaker, OFF; owner yes 26 Dec 2026): a new dot kolam each time, or the one that belongs to a name. Worked out and drawn on the phone (core.ts).
// In a chat it travels as a few characters and draws itself line by line on the other phone, also in an encrypted chat.
import React, { useEffect, useId, useMemo, useRef, useState } from 'react';
import { Animated, Easing, Platform, Pressable, Text, useWindowDimensions, View } from 'react-native';
import Svg, { Circle, Defs, LinearGradient, Path, Rect, Stop } from 'react-native-svg';
import { t as $t } from '../lib/config';
import { openRoute } from '../lib/guard';
import { useReduceMotion } from '../lib/motion';
import { savePng } from '../lib/savePng';
import { Btn, Card, Chip, Field } from '../components/UI';
import { line, Page, useDo, wrap } from '../ideas/kit';
import { withVault } from '../components/VaultGate';
import { DUR } from '../theme/motionTokens';
import { C, S, T, vfs } from '../theme/tokens';
import { kolam, kolamToken, parseEngine, seedOf, type Kolam, type KolamSpec, type KolamStyle } from './core';
import { SendTo } from './SendTo';
import { CC } from '../chat/theme';
import { chat } from '../chat/useChat';

const K = 'app.engines.Kolam.';
/** ground from top to bottom, dots, and the colours the lines take in turn. */
export const LOOKS: { ground: [string, string]; dot: string; lines: string[] }[] = [
  { ground: ['#8A3B22', '#5E2413'], dot: '#FFD9B8', lines: ['#FFF8EE'] }, { ground: ['#1B1650', '#0B1022'], dot: '#FFFFFF', lines: ['#A08FFF', '#FF8A6B', '#FFC24D', '#7FAAFF'] },
  { ground: ['#FFF6DF', '#FFE2B0'], dot: '#8A3B22', lines: ['#C8203A', '#1638B8', '#C25A00', '#6A2BB8'] }, { ground: ['#E8472B', '#F7A21B'], dot: '#FFF3D6', lines: ['#FFFFFF'] },
  { ground: ['#2F6BFF', '#6A4DFF'], dot: '#FFD36B', lines: ['#FFFFFF'] }, { ground: ['#FFFFFF', '#F3F6FF'], dot: '#FF6A4D', lines: ['#1638B8'] },
];
const lookNames = () => [$t(K + 'earth', 'Red earth'), $t(K + 'night', 'Night'), $t(K + 'festival', 'Festival'), $t(K + 'sunrise', 'Sunrise'), $t(K + 'blue', 'Blue'), $t(K + 'paper', 'Paper')];
const made = new Map<string, Kolam>();
/** Each kolam is worked out once, also when a chat shows it again. */
export function kolamOf(s: KolamSpec): Kolam {
  const k = `${s.seed}|${s.n}|${s.style}`; let v = made.get(k); if (!v) { v = kolam(s.seed, s.n, s.style); if (made.size >= 60) made.delete(made.keys().next().value!); made.set(k, v); } return v;
}
/** What a person hears, or reads under the picture. Only a kolam that really is one line is called one. */
const about = (k: Kolam) => (k.lines.length === 1 ? $t(K + 'one_line', 'Drawn in one line, without lifting the hand') : $t(K + 'n_lines', '{n} closed lines').replace('{n}', String(k.lines.length)));

const Line = Animated.createAnimatedComponent(Path);
/** The picture. It draws itself when it comes, and again each time `turn` changes; with less motion it is simply there. */
export function KolamArt({ spec, size, turn = 0, still, svg, round = 22 }: { spec: KolamSpec; size: number; turn?: number; still?: boolean; svg?: React.RefObject<any>; round?: number }) {
  const k = kolamOf(spec), look = LOOKS[spec.look] ?? LOOKS[0], rm = useReduceMotion(), id = 'kolam' + useId().replace(/[^a-zA-Z0-9]/g, ''), cell = k.size * 0.92 / (spec.n + 1);
  const groups = useMemo(() => look.lines.map((c, g) => { const at = k.lines.map((_, i) => i).filter(i => i % look.lines.length === g); return { c, d: at.map(i => k.lines[i]).join(''), len: Math.max(0, ...at.map(i => k.lens[i])) }; }).filter(g => g.d), [k, look]);
  const p = useRef(new Animated.Value(1)).current, [drawn, setDrawn] = useState(true); const quiet = still || rm;
  useEffect(() => {
    if (quiet) { p.setValue(1); setDrawn(true); return; }
    p.setValue(0); setDrawn(false); const a = Animated.timing(p, { toValue: 1, duration: DUR.ambient, easing: Easing.inOut(Easing.quad), useNativeDriver: false }); a.start(({ finished }) => { if (finished) setDrawn(true); }); return () => a.stop();
  }, [groups, turn, quiet, p]);
  return <View accessible accessibilityRole="image" accessibilityLabel={`${$t(K + 'title', 'Kolam')}. ${about(k)}`} style={{ width: size, height: size, borderRadius: round, overflow: 'hidden' }}>
    <Svg ref={svg} width={size} height={size} viewBox={`0 0 ${k.size} ${k.size}`}>
      <Defs><LinearGradient id={id} x1="0" y1="0" x2="0" y2="1"><Stop offset="0" stopColor={look.ground[0]} /><Stop offset="1" stopColor={look.ground[1]} /></LinearGradient></Defs>
      <Rect x={0} y={0} width={k.size} height={k.size} fill={`url(#${id})`} />
      {k.dots.map(([x, y], i) => <Circle key={i} cx={x} cy={y} r={cell * 0.085} fill={look.dot} />)}
      {groups.map(g => <Line key={g.c} d={g.d} fill="none" stroke={g.c} strokeWidth={cell * 0.13} strokeLinecap="round" strokeLinejoin="round" {...(drawn ? {} : { strokeDasharray: [g.len, g.len], strokeDashoffset: p.interpolate({ inputRange: [0, 1], outputRange: [g.len, 0] }) })} />)}
    </Svg></View>;
}

/** A kolam in a chat. A tap draws it again. */
export function KolamCard({ spec, me, fresh, convId }: { spec: KolamSpec; me: boolean; fresh?: boolean; convId?: string }) {
  const [turn, setTurn] = useState(0), k = kolamOf(spec); const ink = me ? '#fff' : CC.ink;
  return <View style={{ width: 216 }}>
    <Pressable accessibilityRole="button" accessibilityLabel={`${$t(K + 'title', 'Kolam')}. ${about(k)}`} accessibilityHint={$t(K + 'again_h', 'Draws it again')} onPress={() => setTurn(x => x + 1)}><KolamArt spec={spec} size={216} turn={turn} still={!fresh && !turn} round={16} /></Pressable>
    <Text style={[T.small, { marginTop: S.xs, color: ink }]}>{about(k)}</Text>
    <Pressable accessibilityRole="button" onPress={() => openRoute('KolamMaker', { convId, kolam: kolamToken(spec) })} style={{ minHeight: 44, justifyContent: 'center' }}><Text style={{ fontSize: vfs(14), fontWeight: '700', color: me ? ink : CC.teal, textDecorationLine: 'underline' }}>{$t(K + 'make_mine', 'Make my own')}</Text></Pressable></View>;
}

const fresh = () => Math.floor(Math.random() * 2 ** 32);
/** Another kolam than the one on the screen: small one-line kolams come back often. */
const another = (now: KolamSpec): KolamSpec => { const was = kolamOf(now).lines.join(); for (let i = 0; i < 12; i++) { const s = { ...now, seed: fresh() }; if (kolamOf(s).lines.join() !== was) return s; } return { ...now, seed: fresh() }; };
export const KolamMaker = withVault('KolamMaker', KolamMakerScreen);
function KolamMakerScreen({ route, navigation }: any) {
  const convId: string | undefined = route?.params?.convId; const [spec, setSpec] = useState<KolamSpec>(() => { const c = parseEngine(route?.params?.kolam); return c?.t === 'kolam' ? { seed: c.seed, n: c.n, style: c.style, look: c.look } : { seed: fresh(), n: 8, style: 'one', look: 0 }; });
  const [turn, setTurn] = useState(0), [word, setWord] = useState(''), [pick, setPick] = useState(false); const svg = useRef<any>(null), { run, busy, toast, show } = useDo(); const { width } = useWindowDimensions(), size = Math.min(width - 2 * S.lg - 2 * S.md, 420), names = lookNames(), k = kolamOf(spec);
  // a name makes its own kolam a moment after the last letter, so it isn't drawn again for every key
  useEffect(() => { const w = word.trim(); if (!w) return; const t = setTimeout(() => setSpec(s => ({ ...s, seed: seedOf(w) })), 350); return () => clearTimeout(t); }, [word]);
  const png = (px: number) => new Promise<string>((ok, no) => { const wrong = () => no(new Error($t(K + 'no_pic', 'The picture could not be made here.'))); if (!svg.current?.toDataURL) return wrong(); const t = setTimeout(wrong, 10_000); svg.current.toDataURL((x: string) => { clearTimeout(t); x ? ok(x.replace(/^data:image\/png;base64,/, '').replace(/\s/g, '')) : wrong(); }, { width: px, height: px }); });
  const save = () => run(async () => { if (await savePng(await png(1080), 'kolam')) show($t(K + 'saved', 'Picture saved')); });
  const post = () => run(async () => { const b = await png(1080); let uri = `data:image/png;base64,${b}`; if (Platform.OS !== 'web') { const { File, Paths } = require('expo-file-system'); const f = new File(Paths.cache, `kolam-${Date.now()}.png`); await f.write(b, { encoding: 'base64' }); uri = f.uri; }
    navigation.navigate('Main', { screen: 'Create', params: { captured: [{ uri, mime: 'image/png', kind: 'image', name: 'kolam.png', width: 1080, height: 1080 }] } }, { pop: true }); });
  const styles: [KolamStyle, string][] = [['one', $t(K + 'style_one', 'One line')], ['mirror', $t(K + 'style_mirror', 'Many lines')]]; const sizes: [number, string][] = [[6, $t(K + 'small', 'Small')], [8, $t(K + 'middle', 'Medium')], [10, $t(K + 'large', 'Large')]];
  return <Page title={$t(K + 'title', 'Kolam')} sub={$t(K + 'sub', 'A new one each time, or the one of your name')} toast={toast}>
    <Card style={{ gap: S.sm, alignItems: 'center' }}>
      <Pressable accessibilityRole="button" accessibilityLabel={`${$t(K + 'title', 'Kolam')}. ${about(k)}`} accessibilityHint={$t(K + 'again_h', 'Draws it again')} onPress={() => setTurn(x => x + 1)}><KolamArt svg={svg} spec={spec} size={size} turn={turn} /></Pressable>
      <Text accessibilityLiveRegion="polite" style={[T.small, { textAlign: 'center' }]}>{about(k)}</Text>
      <Btn icon="wand" title={$t(K + 'new', 'New kolam')} onPress={() => { setWord(''); setSpec(another); }} style={{ alignSelf: 'stretch' }} />
      <View style={[wrap, { justifyContent: 'center' }]}>
        {convId ? <Btn small icon="send" title={$t(K + 'send_here', 'Send in the chat')} disabled={busy} onPress={() => run(async () => { await chat.sendWords(convId, kolamToken(spec)); navigation.goBack(); })} />
          : <Btn small kind="ghost" icon="send" title={$t(K + 'send', 'Send to a friend')} disabled={busy} onPress={() => setPick(x => !x)} />}
        <Btn small kind="ghost" icon="image" title={$t(K + 'post', 'Post it')} disabled={busy} onPress={post} /><Btn small kind="ghost" icon="download" title={$t(K + 'save', 'Save the picture')} disabled={busy} onPress={save} /></View>
      {pick ? <SendTo words={kolamToken(spec)} onDone={to => { setPick(false); show(to); }} /> : null}</Card>
    <Card style={{ gap: S.sm }}><Field label={$t(K + 'word', 'Kolam of a name')} value={word} onChangeText={setWord} maxLength={40} placeholder={$t(K + 'word_p', 'Write a name or a word')} autoCorrect={false} /><Text style={T.small}>{$t(K + 'word_n', 'The same name always gives the same kolam. The name stays on this phone.')}</Text></Card>
    <Card style={{ gap: S.md }}>
      <View style={wrap}>{styles.map(([v, n]) => <Chip key={v} label={n} active={spec.style === v} onPress={() => setSpec(s => ({ ...s, style: v }))} />)}</View>
      <View style={wrap}>{sizes.map(([v, n]) => <Chip key={v} label={n} active={spec.n === v} onPress={() => setSpec(s => ({ ...s, n: v }))} />)}</View>
      <View style={[line, { flexWrap: 'wrap' }]}>{LOOKS.map((l, i) => <Pressable key={i} accessibilityRole="button" accessibilityLabel={names[i]} accessibilityState={{ selected: spec.look === i }} onPress={() => setSpec(s => ({ ...s, look: i }))} style={{ width: 48, height: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center', borderWidth: 3, borderColor: spec.look === i ? C.violet : 'transparent' }}>
        <View style={{ width: 38, height: 38, borderRadius: 19, backgroundColor: l.ground[0], borderWidth: 1, borderColor: C.line, alignItems: 'center', justifyContent: 'center' }}><View style={{ width: 18, height: 18, borderRadius: 9, borderWidth: 3, borderColor: l.lines[0] }} /></View></Pressable>)}</View></Card>
  </Page>;
}
