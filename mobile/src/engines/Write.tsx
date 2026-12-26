// "Write by hand" (features.handWrite, OFF; owner yes 26 Dec 2026): write one letter with a finger and it becomes text, in Tamil, Hindi (also Marathi), Telugu, Kannada, Malayalam, Bengali, Gujarati and English.
// writeRules.ts does the sums on this phone; no line and no word leaves it, and nothing is learned from how a person writes. A sure letter is put in the text after a short pause; the others that fit stay one tap away.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { PanResponder, Pressable, Text, useWindowDimensions, View } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import Svg, { Line, Path } from 'react-native-svg';
import { shownLang, t as $t, useConfig } from '../lib/config';
import { buzz } from '../lib/comfort';
import { Btn, Card, Chip } from '../components/UI';
import { withVault } from '../components/VaultGate';
import { chat } from '../chat/useChat';
import { Note, Page, useDo, wrap } from '../ideas/kit';
import { C, R, S, T, vfs } from '../theme/tokens';
import { useChoice, useMost } from './choice';
import { useKept } from './keep';
import { SendTo } from './SendTo';
import { SCRIPTS } from './writeData';
import { alike, guess, inkOf, SCRIPT_OF, withSign, type Pt } from './writeRules';

const K = 'app.engines.Write.', EVERY = ['ta', 'hi', 'te', 'kn', 'ml', 'bn', 'gu', 'en'], SURE = 0.6, WAIT = 1000, NONE: Pt[][] = [];
const NAMES: Record<string, string> = { ta: 'தமிழ்', hi: 'हिन्दी · मराठी', te: 'తెలుగు', kn: 'ಕನ್ನಡ', ml: 'മലയാളം', bn: 'বাংলা', gu: 'ગુજરાતી', en: 'English' };
const pathOf = (l: Pt[]) => l.map((p, i) => `${i ? 'L' : 'M'}${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join('') + (l.length === 1 ? 'l0.1 0' : '');

/** The place to write on. The finger belongs to it, so the page does not scroll away under a letter. */
function Pad({ size, lines, onLines, onDown }: { size: number; lines: Pt[][]; onLines: (l: Pt[][]) => void; onDown: () => void }) {
  const [now, setNow] = useState<Pt[] | null>(null), live = useRef<Pt[]>([]), st = useRef({ size, lines, onLines, onDown }); st.current = { size, lines, onLines, onDown };
  const pan = useRef(PanResponder.create({
    onStartShouldSetPanResponder: () => true, onMoveShouldSetPanResponder: () => true, onPanResponderTerminationRequest: () => false, onShouldBlockNativeResponder: () => true,
    onPanResponderGrant: e => { st.current.onDown(); live.current = [spot(e)]; setNow(live.current); }, onPanResponderMove: e => { const p = spot(e), l = live.current[live.current.length - 1]; if (l && Math.hypot(p.x - l.x, p.y - l.y) < 1.5) return; live.current = [...live.current, p]; setNow(live.current); },
    onPanResponderRelease: end, onPanResponderTerminate: end,
  })).current;
  function spot(e: any): Pt { const m = st.current.size, f = (v: number) => Math.max(0, Math.min(m, v)); return { x: f(e.nativeEvent.locationX), y: f(e.nativeEvent.locationY) }; }
  function end() { const l = live.current; live.current = []; setNow(null); if (l.length) st.current.onLines([...st.current.lines, l]); }
  return <View {...pan.panHandlers} accessible accessibilityRole="image" accessibilityLabel={$t(K + 'pad', 'Write one letter here with your finger')} style={{ width: size, height: size, alignSelf: 'center', borderRadius: R.lg, borderWidth: 1, borderColor: C.line, backgroundColor: C.track, overflow: 'hidden' }}>
    <Svg pointerEvents="none" width={size} height={size}><Line x1={16} x2={size - 16} y1={size * 0.28} y2={size * 0.28} stroke={C.line} strokeWidth={1} /><Line x1={16} x2={size - 16} y1={size * 0.72} y2={size * 0.72} stroke={C.line} strokeWidth={1} />
      {[...lines, ...(now ? [now] : [])].map((l, i) => <Path key={i} d={pathOf(l)} stroke={C.ink} strokeWidth={9} strokeLinecap="round" strokeLinejoin="round" fill="none" />)}</Svg></View>;
}
function Key({ label, name, on, onPress }: { label: string; name?: string; on?: boolean; onPress: () => void }) {
  return <Pressable accessibilityRole="button" accessibilityLabel={name ?? label} onPress={() => { buzz(); onPress(); }} style={{ minWidth: 52, minHeight: 52, paddingHorizontal: 10, borderRadius: R.md, alignItems: 'center', justifyContent: 'center', borderWidth: on ? 2 : 1, borderColor: on ? C.violet : C.line, backgroundColor: on ? C.violetSoft : C.surface }}>
    <Text style={{ fontSize: vfs(22), fontWeight: '700', color: C.ink }}>{label}</Text></Pressable>;
}

// It can send into one chat, so the cover of a locked chat comes first.
export const HandWrite = withVault('HandWrite', HandWriteScreen);
function HandWriteScreen({ route, navigation }: any) {
  const convId: string | undefined = route?.params?.convId, may = useChoice('writeLangs', EVERY), most = useMost('writeLetters', 300), own = SCRIPT_OF[useConfig(c => shownLang(c.cfg)) || 'en'] ?? 'en', list = EVERY.filter(l => may.includes(l)), { width } = useWindowDimensions();
  const [kept, keep] = useKept<string>('writeLang', '', x => (typeof x === 'string' ? x : '')), lang = list.includes(kept) ? kept : list.includes(own) ? own : list[0], { run, busy, toast, show } = useDo();
  const [parts, setParts] = useState<string[]>([]), [lines, setLines] = useState<Pt[][]>(NONE), [fits, setFits] = useState<string[]>([]), [put, setPut] = useState(false), [none, setNone] = useState(false), [pick, setPick] = useState(false), later = useRef<ReturnType<typeof setTimeout> | null>(null);
  const script = lang ? SCRIPTS[lang] : undefined, words = parts.join('').trim(), full = parts.join('').length >= most, last = parts[parts.length - 1], size = Math.min(width - 2 * S.lg - 2 * S.md, 300);
  const wait = () => { if (later.current) clearTimeout(later.current); later.current = null; }; useEffect(() => wait, []);
  const clean = () => { wait(); setLines(NONE); setFits([]); setPut(false); setNone(false); };
  const type = (c: string) => { if (full) return show($t(K + 'full', 'The text is full. Send it or copy it first.'), 'err'); setParts(p => [...p, c]); };
  // a letter may need several lines: each new line looks again, and only a pause ends the letter
  const drawn = (l: Pt[][]) => { wait(); setLines(l); if (!script) return; later.current = setTimeout(() => {
    const g = guess(script, inkOf(l), 5), all = alike(g.map(x => x.c)); setPut(false); setFits(all); setNone(!g.length); if (!g.length || g[0]!.p < SURE) return;
    later.current = setTimeout(() => { later.current = null; if (full) return; setParts(p => [...p, g[0]!.c]); setLines(NONE); setPut(true); }, WAIT); }, 180); };
  const choose = (c: string) => { wait(); if (full && !put) return type(c); if (put) setParts(p => [...p.slice(0, -1), c]); else type(c); setLines(NONE); setPut(true); };
  const signs = useMemo(() => (script?.signs ?? []).map(s => [s, withSign(last, s, script!.signs)] as const).filter(([, w]) => w), [script, last]);
  const change = (w: string) => { wait(); setFits([]); setPut(false); setParts(p => [...p.slice(0, -1), w]); };
  if (!lang || !script) return <Page title={$t(K + 'title', 'Write by hand')}><Card><Note>{$t(K + 'nothing', 'No language is switched on at the moment.')}</Note></Card></Page>;
  return <Page title={$t(K + 'title', 'Write by hand')} sub={$t(K + 'sub', 'One letter at a time, with your finger')} toast={toast}>
    {list.length > 1 ? <View style={wrap}>{list.map(l => <Chip key={l} label={NAMES[l]!} active={l === lang} onPress={() => { clean(); keep(l); }} />)}</View> : null}
    <Card style={{ gap: S.sm }}>
      <Text accessibilityLiveRegion="polite" selectable style={{ minHeight: 40, fontSize: vfs(24), lineHeight: vfs(38), color: words ? C.ink : C.inkSoft }}>{parts.length ? parts.join('') : $t(K + 'here', 'Your text comes here')}</Text>
      <Pad size={size} lines={lines} onLines={drawn} onDown={() => { wait(); if (put) { setPut(false); setFits([]); } setNone(false); }} />
      <View style={[wrap, { minHeight: 52, alignItems: 'center' }]}>{fits.length ? fits.map((c, i) => <Key key={c} label={c} on={put ? c === last : !i} onPress={() => choose(c)} />) : <Note>{none ? $t(K + 'again', 'I could not read that. Write it a little bigger.') : $t(K + 'how', 'Write a letter. A sure one goes into the text by itself, or tap the right one.')}</Note>}</View>
      {signs.length ? <View style={wrap}>{signs.map(([s, w]) => <Key key={s} label={w!} onPress={() => change(w!)} />)}</View> : null}
      <View style={wrap}><Btn small kind="ghost" title={$t(K + 'space', 'Space')} disabled={!parts.length || full} onPress={() => { clean(); type(' '); }} />
        {lang === 'en' ? <Btn small kind="ghost" title={$t(K + 'big', 'Capital letter')} disabled={!last || !/[a-z]/i.test(last)} onPress={() => change(last === last!.toUpperCase() ? last!.toLowerCase() : last!.toUpperCase())} /> : null}
        <Btn small kind="ghost" icon="undo" title={lines.length ? $t(K + 'wipe', 'Wipe the letter') : $t(K + 'del', 'Delete one')} disabled={!lines.length && !parts.length} onPress={() => { const draw = lines.length; clean(); if (!draw) setParts(p => p.slice(0, -1)); }} /></View></Card>
    <Card style={{ gap: S.sm }}><View style={wrap}>
      {convId ? <Btn small icon="send" title={$t(K + 'send_here', 'Send in the chat')} disabled={busy || !words} onPress={() => run(async () => { await chat.sendWords(convId, words); navigation.goBack(); })} />
        : <Btn small icon="send" title={$t(K + 'send', 'Send to a friend')} disabled={busy || !words} onPress={() => setPick(x => !x)} />}
      <Btn small kind="ghost" title={$t(K + 'copy', 'Copy')} disabled={!words} onPress={() => run(async () => { await Clipboard.setStringAsync(words); show($t(K + 'copied', 'Copied')); })} /></View>
      {pick && words && !convId ? <SendTo words={words} onDone={to => { setPick(false); show(to); }} /> : null}
      <Note>{$t(K + 'own', 'Your writing is read on this phone. It is not sent to us, not kept, and nothing is learned from it.')}</Note></Card>
  </Page>;
}
