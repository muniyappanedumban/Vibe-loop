// The singing teacher (features.swaraTutor, OFF; owner yes 26 Dec 2026): one sings Sa Ri Ga Ma and sees one's own voice as a light on a ladder: too low, too high, or right on the step. South and north Indian names,
// six ragas, the first lessons every child learns. The phone listens only while the page is open and one has pressed Sing; the voice becomes a few numbers and is never kept or sent (useEar.ts, swara.ts).
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Animated, Platform, Pressable, Text, View } from 'react-native';
import { useReduceMotion } from '../lib/motion';
import { LinearGradient } from 'expo-linear-gradient';
import { useAudioPlayer } from 'expo-audio';
import { t as $t, useConfig } from '../lib/config';
import { buzz } from '../lib/comfort';
import { openRoute } from '../lib/guard';
import { useOneSound } from '../lib/oneSound';
import { audio } from '../lib/sound';
import { stayAwake } from '../lib/stayAwake';
import { Btn, Card, Chip } from '../components/UI';
import { withVault } from '../components/VaultGate';
import { CC } from '../chat/theme';
import { chat } from '../chat/useChat';
import { Head, Note, Page, useDo, wrap } from '../ideas/kit';
import { DUR, EASE } from '../theme/motionTokens';
import { C, S, T, vfs } from '../theme/tokens';
import { useChoice } from './choice';
import { parseEngine, RATE, swaraToken, wavOf } from './core';
import { loud, pitch } from './hear';
import { useKept } from './keep';
import { SendTo } from './SendTo';
import { against, begin, follow, HOW, lesson, LESSONS, nameOf, RAGAS, RAGA_NAME, report, SA, saOf, sung, type How, type LessonId, type Raga, type School, type Sing } from './swaraRules';
import { canHear, cantHear, useEar } from './useEar';

const K = 'app.engines.Swara.', EVERY = LESSONS.map(l => l.id as string), RAGA = Object.keys(RAGAS) as Raga[], SIZE = 1024, MS = 64, TALL = 288, STEP = TALL / 15;
const lessonName = (id: LessonId): string => ({ stairs: $t(K + 'stairs', 'Up and down'), pairs: $t(K + 'pairs', 'Each note twice'), sarali2: $t(K + 'sarali2', 'Sarali 2'), sarali3: $t(K + 'sarali3', 'Sarali 3'), threes: $t(K + 'threes', 'In threes'), fours: $t(K + 'fours', 'In fours') })[id];
const howName = (h: How): string => ({ easy: $t(K + 'easy', 'Easy'), normal: $t(K + 'normal', 'Normal'), strict: $t(K + 'strict', 'Strict') })[h];
type Kept = { school: School; raga: Raga; id: LessonId; sa: number; how: How; best: Record<string, number> };
const FIRST: Kept = { school: 'south', raga: 'mayamalavagowla', id: 'stairs', sa: 2, how: 'easy', best: {} };
const read = (r: any): Kept => ({ school: r?.school === 'north' ? 'north' : 'south', raga: RAGA.includes(r?.raga) ? r.raga : FIRST.raga, id: EVERY.includes(r?.id) ? r.id : FIRST.id, sa: Number.isInteger(r?.sa) && r.sa >= 0 && r.sa < SA.length ? r.sa : FIRST.sa, how: r?.how in HOW ? r.how : FIRST.how, best: r?.best && typeof r.best === 'object' ? r.best : {} });

/** The lesson from a teacher or a friend in a chat: a tap opens the page with it. */
export function SwaraCard({ at, me, convId }: { at: { lesson: number; raga: number; sa: number }; me: boolean; convId?: string }) {
  const l = LESSONS[at.lesson], r = RAGA[at.raga], ink = me ? '#fff' : CC.ink, notes = lesson(l.id, r).slice(0, 8);
  return <Pressable accessibilityRole="button" onPress={() => openRoute('SwaraTutor', { convId, at: swaraToken(at) })} style={{ width: 224, gap: 6 }}><Text style={{ color: ink, fontWeight: '800', fontSize: vfs(15) }}>{$t(K + 'card', 'A singing lesson')}</Text><Text style={{ color: ink, fontSize: vfs(14) }}>{lessonName(l.id)} · {RAGA_NAME[r].south}</Text>
    <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 4, height: 46 }}>{notes.map((n, i) => <View key={i} style={{ width: 22, height: 14 + n.semi * 2.5, borderRadius: 7, backgroundColor: me ? 'rgba(255,255,255,.32)' : CC.tealSoft }} />)}</View><Text style={{ color: me ? '#fff' : CC.teal, fontWeight: '700', textDecorationLine: 'underline', paddingVertical: 8 }}>{$t(K + 'sing_it', 'Sing it')}</Text></Pressable>;
}

function First({ uri, onEnd }: { uri: string; onEnd: () => void }) {
  const p = useAudioPlayer(uri, { updateInterval: 250 }), end = useRef(onEnd); end.current = onEnd; useOneSound(p);
  useEffect(() => { let here = true, heard = false; const s = p.addListener('playbackStatusUpdate', st => { if (st.playing) heard = true; if (heard && (st.didJustFinish || (!st.playing && !st.isBuffering))) end.current(); }); audio.playback().then(() => { if (here) p.play(); }).catch(() => end.current()); return () => { here = false; s.remove(); }; }, [p]); return null;
}

/** The ladder: every step of the raga; the asked one shines, and a light climbs where the voice is. */
function Ladder({ raga, school, want, y, seen, tone }: { raga: Raga; school: School; want: number | null; y: Animated.Value; seen: boolean; tone: 'right' | 'near' | 'off' }) {
  const steps = [...RAGAS[raga], 12], at = (s: number) => TALL - (s + 1.5) * STEP, colour = tone === 'right' ? '#35D39A' : tone === 'near' ? '#FFC857' : '#FF7A6B';
  return <LinearGradient colors={['#1B1440', '#3A2470', '#7A3B63']} start={{ x: 0, y: 0 }} end={{ x: 0.4, y: 1 }} style={{ height: TALL, borderRadius: 24, overflow: 'hidden' }}>
    {steps.map(s => { const on = want !== null && want === s; return <View key={s} style={{ position: 'absolute', left: 0, right: 0, top: at(s) - 12, height: 24, flexDirection: 'row', alignItems: 'center' }}><Text allowFontScaling={false} style={{ width: 62, textAlign: 'right', paddingRight: 10, color: '#fff', opacity: on ? 1 : 0.72, fontWeight: on ? '800' : '600', fontSize: on ? 18 : 14 }}>{nameOf(s, school)}</Text><View style={{ flex: 1, marginRight: 16, height: on ? 6 : 2, borderRadius: 3, backgroundColor: on ? '#FFE08A' : 'rgba(255,255,255,0.28)' }} /></View>; })}
    <Animated.View pointerEvents="none" style={{ position: 'absolute', top: -15, left: '58%', width: 30, height: 30, borderRadius: 15, backgroundColor: colour, borderWidth: 3, borderColor: '#fff', opacity: seen ? 1 : 0.18, transform: [{ translateY: y }] }} /></LinearGradient>;
}

export const SwaraTutor = withVault('SwaraTutor', SwaraTutorScreen);
function SwaraTutorScreen({ route, navigation }: any) { const convId: string | undefined = route?.params?.convId; return canHear ? <Teacher sent={route?.params?.at} convId={convId} navigation={navigation} /> : <Page title={$t(K + 'title', 'Singing teacher')}><Card><Text style={T.body}>{cantHear()}</Text></Card></Page>; }
function Teacher({ sent, convId, navigation }: { sent?: any; convId?: string; navigation: any }) {
  const rm = useReduceMotion(), may = useChoice('swaraLessons', EVERY), share = useChoice('swaraShare', true), sends = useConfig(x => x.cfg.modules.chat !== false); const { run, busy, toast, show } = useDo();
  const [k, keep] = useKept<Kept>('swara', FIRST, read), [sing, setSing] = useState<Sing>(begin), [finding, setFinding] = useState(false), [first, setFirst] = useState<string | null>(null), [over, setOver] = useState(false), [seen, setSeen] = useState(false), [tone, setTone] = useState<'right' | 'near' | 'off'>('off'), [pick, setPick] = useState<'lesson' | 'score' | null>(null);
  useEffect(() => { const c = parseEngine(sent); if (c?.t === 'swara') keep(x => ({ ...x, id: LESSONS[c.at.lesson].id, raga: RAGA[c.at.raga], sa: c.at.sa })); }, []);
  const list = LESSONS.filter(l => may.includes(l.id)), id = may.includes(k.id) ? k.id : list[0]?.id ?? 'stairs', notes = useMemo(() => lesson(id, k.raga), [id, k.raga]), sa = SA[k.sa][1]; const y = useRef(new Animated.Value(TALL)).current, now = useRef(sing), heard = useRef<number[]>([]), look = useRef({ seen: false, tone: 'off' as 'right' | 'near' | 'off' });
  const move = useCallback((semi: number) => { const to = TALL - (Math.max(-1.4, Math.min(13.4, semi)) + 1.5) * STEP; if (rm) y.setValue(to); else Animated.timing(y, { toValue: to, duration: DUR.flick, easing: EASE.out, useNativeDriver: true }).start(); }, [y, rm]);
  const piece = (x: Float32Array) => {
    const q = loud(x) > 0.007 ? pitch(x) : null, f = q && q.sure > 0.7 ? q.f : null;
    if (finding) { if (f) heard.current.push(f); if (heard.current.length >= 28) { const s = saOf(heard.current); ear.stop(); setFinding(false); if (s) { const i = SA.reduce((best, [, v], j) => { const d = (z: number) => Math.abs(((12 * Math.log2(s / z)) % 12 + 18) % 12 - 6); return d(v) < d(SA[best][1]) ? j : best; }, 0); keep(o => ({ ...o, sa: i })); show($t(K + 'found', 'Your Sa is {n}').replace('{n}', SA[i][0])); } } return; }
    const s = now.current; if (s.at >= notes.length) return; const t = follow(s, f, sa, notes, k.how, MS); now.current = t; const st = { seen: f !== null, tone: 'off' as 'right' | 'near' | 'off' };
    if (f !== null) { const a = against(f, sa, notes[s.at].semi); st.tone = Math.abs(a.off) <= HOW[k.how] ? 'right' : Math.abs(a.off) < 110 ? 'near' : 'off'; move(notes[s.at].semi + a.off / 100); } if (st.seen !== look.current.seen || st.tone !== look.current.tone) { look.current = st; setSeen(st.seen); if (st.seen) setTone(st.tone); }
    if (t.at !== s.at) { if (t.done[t.done.length - 1].near) buzz(); setSing(t); if (t.at >= notes.length) { ear.stop(); setOver(true); const part = Math.round(report(t, notes).share * 100), key = `${id}.${k.raga}`; keep(o => ({ ...o, best: { ...o.best, [key]: Math.max(part, Number(o.best[key]) || 0) } })); } }
  };
  const ear = useEar(SIZE, SIZE, piece); useEffect(() => { stayAwake(ear.on, 'swara'); return () => stayAwake(false, 'swara'); }, [ear.on]); useEffect(() => { if (!ear.on) { setFinding(false); setSeen(false); look.current = { seen: false, tone: 'off' }; } }, [ear.on]);
  const again = () => { now.current = begin(); setSing(now.current); setOver(false); setPick(null); }; useEffect(again, [id, k.raga, k.sa, k.how]);
  const start = async () => { setFirst(null); again(); await ear.start(); }, hear = () => run(async () => { ear.stop(); const b = wavOf(sung(notes.slice(0, 32), sa, RATE)); if (Platform.OS === 'web') return URL.createObjectURL(new Blob([b as any], { type: 'audio/wav' })); const { File, Paths } = require('expo-file-system'); const f = new File(Paths.cache, `swara-${id}-${k.raga}-${k.sa}.wav`); if (!f.exists || !f.size) await f.write(b); return f.uri as string; }, undefined, setFirst);
  const r = over ? report(sing, notes) : null, right = r ? Math.round(r.share * notes.length) : 0, title = `${lessonName(id)} · ${RAGA_NAME[k.raga][k.school]}`, best = Number(k.best[`${id}.${k.raga}`]) || 0, at = { lesson: LESSONS.findIndex(l => l.id === id), raga: RAGA.indexOf(k.raga), sa: k.sa };
  const score = $t(K + 'score', 'I sang {l}: {n} of {m} notes right').replace('{l}', title).replace('{n}', String(right)).replace('{m}', String(notes.length));
  return <Page title={$t(K + 'title', 'Singing teacher')} sub={title} toast={toast}>{first ? <First key={first} uri={first} onEnd={() => setFirst(null)} /> : null}
    <Ladder raga={k.raga} school={k.school} want={over ? null : notes[sing.at]?.semi ?? null} y={y} seen={seen} tone={tone} />
    <View accessible accessibilityLabel={$t(K + 'progress', '{n} of {m} notes sung').replace('{n}', String(sing.done.length)).replace('{m}', String(notes.length))} style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 4 }}>{notes.map((n, i) => { const d = sing.done[i], here = i === sing.at && !over; return <View key={i} style={{ minWidth: 32, paddingHorizontal: 5, height: 30, borderRadius: 10, alignItems: 'center', justifyContent: 'center', borderWidth: here ? 2 : 1, borderColor: here ? C.violet : d ? 'transparent' : C.line, backgroundColor: d ? (d.near ? '#1F8A5B' : '#B4531E') : C.surface }}><Text allowFontScaling={false} style={{ fontSize: 13, fontWeight: '700', color: d ? '#fff' : C.ink }}>{nameOf(n.semi, k.school)}</Text></View>; })}</View>
    {r ? <Card style={{ gap: S.sm }}><Text accessibilityRole="alert" style={T.h2}>{$t(K + 'result', '{n} of {m} notes right').replace('{n}', String(right)).replace('{m}', String(notes.length))}</Text>{r.weak.length ? r.weak.map(w => <Text key={w.semi} style={T.body}>{(w.dir === 'low' ? $t(K + 'low', '{s} is a little low. Listen to it once more, then come to it from below, slowly.') : $t(K + 'high', '{s} is a little high. Sing it softer and let it come down.')).replace('{s}', nameOf(w.semi, k.school))}</Text>) : <Text style={T.body}>{$t(K + 'clean', 'Every note stands well. Try a harder lesson.')}</Text>}
      {share ? <View style={wrap}>{convId ? <Btn small icon="send" title={$t(K + 'send_here', 'Send it in the chat')} disabled={busy} onPress={() => run(async () => { await chat.sendWords(convId, score); navigation.goBack(); })} /> : sends ? <Btn small kind="ghost" icon="send" title={$t(K + 'send_score', 'Tell a friend')} onPress={() => setPick(x => (x === 'score' ? null : 'score'))} /> : null}</View> : null}{pick === 'score' ? <SendTo words={score} onDone={m => { setPick(null); show(m); }} /> : null}</Card> : null}
    <Card style={{ gap: S.sm }}><View style={wrap}><Btn icon={ear.on && !finding ? 'pause' : 'mic'} title={ear.on && !finding ? $t(K + 'stop', 'Stop') : over ? $t(K + 'again', 'Sing again') : $t(K + 'sing', 'Sing')} disabled={busy} onPress={() => (ear.on && !finding ? ear.stop() : start())} /><Btn kind="ghost" icon={first ? 'pause' : 'play'} title={first ? $t(K + 'stop', 'Stop') : $t(K + 'hear', 'Hear it first')} disabled={busy || ear.on} onPress={() => (first ? setFirst(null) : hear())} /></View>
      {ear.said ? <Text accessibilityRole="alert" style={T.body}>{ear.said}</Text> : null}<Note>{ear.on && !finding ? $t(K + 'hold', 'Hold the shining note until the light stands on it. The lesson waits for you.') : $t(K + 'private', 'The phone listens only while you sing. Your voice is not kept and not sent.')}</Note>{best ? <Note>{$t(K + 'best', 'Your best here: {n}%').replace('{n}', String(best))}</Note> : null}</Card>
    <Card style={{ gap: S.sm }}><Head>{$t(K + 'lesson', 'Lesson')}</Head><View style={wrap}>{list.map(l => <Chip key={l.id} label={lessonName(l.id)} active={id === l.id} onPress={() => keep(o => ({ ...o, id: l.id }))} />)}</View><Head>{$t(K + 'raga', 'Raga')}</Head><View style={wrap}>{RAGA.map(x => <Chip key={x} label={RAGA_NAME[x][k.school]} active={k.raga === x} onPress={() => keep(o => ({ ...o, raga: x }))} />)}</View></Card>
    <Card style={{ gap: S.sm }}><Head>{$t(K + 'sa', 'Your Sa')}</Head><Note>{$t(K + 'sa_why', 'Where your Sa stands, in kattai. Not sure? Hum the Sa that feels easy, and it is found for you.')}</Note><View style={wrap}>{SA.map(([n], i) => <Chip key={n} label={n} active={k.sa === i} onPress={() => keep(o => ({ ...o, sa: i }))} />)}</View><Btn small kind="ghost" icon="wave" style={{ alignSelf: 'flex-start' }} title={finding ? $t(K + 'humming', 'Listening… hum your Sa') : $t(K + 'find', 'Find my Sa')} disabled={ear.on && !finding} onPress={async () => { if (finding) { ear.stop(); return; } heard.current = []; setFirst(null); setFinding(true); if (!(await ear.start())) setFinding(false); }} />
      <Head>{$t(K + 'names', 'Names and strictness')}</Head><View style={wrap}><Chip label={$t(K + 'south', 'South Indian')} active={k.school === 'south'} onPress={() => keep(o => ({ ...o, school: 'south' }))} /><Chip label={$t(K + 'north', 'North Indian')} active={k.school === 'north'} onPress={() => keep(o => ({ ...o, school: 'north' }))} /></View><View style={wrap}>{(Object.keys(HOW) as How[]).map(h => <Chip key={h} label={howName(h)} active={k.how === h} onPress={() => keep(o => ({ ...o, how: h }))} />)}</View></Card>
    {sends ? <Card style={{ gap: S.sm }}><Note>{$t(K + 'teach', 'Are you a teacher? Send this lesson in a chat; your student sings it and sends you the result.')}</Note><Btn small kind="ghost" icon="send" style={{ alignSelf: 'flex-start' }} title={$t(K + 'send_lesson', 'Send this lesson')} onPress={() => setPick(x => (x === 'lesson' ? null : 'lesson'))} />{pick === 'lesson' ? <SendTo words={swaraToken(at)} onDone={m => { setPick(null); show(m); }} /> : null}</Card> : null}
  </Page>;
}
