// People who move (owner 26 Dec 2026, features.avatarMove, OFF; needs avatarPeople): choose one of our invented 3D people, choose what they do, one thing after another, and write or speak a line.
// All of it is drawn and worked out on this phone: the lips follow the written words, or how loud the recording is. Neither the words nor the recording is sent. Which people and movements are offered is the admin's choice.
import React, { useEffect, useRef, useState } from 'react';
import { Image, Platform, Pressable, ScrollView, Text, View } from 'react-native';
import { File } from 'expo-file-system';
import { call, useSession } from '../../../lib/api';
import { personSays } from '../../../lib/avatarPeople';
import { t as $t } from '../../../lib/config';
import { firstMoves, groupsOf, LETTERS, lipsOf, MOST, scenesOf, sceneMoves, toPage, VOICE, withMove, without, type Scene } from '../../../lib/live27/move';
import { C, S, T } from '../../../theme/tokens';
import { useVoiceRecorder, VoicePlayer } from '../../../chat/VoiceNote';
import { ListLoading } from '../../ListStates';
import { Btn, Chip, Field } from '../../UI';
import { LivePhoto } from '../LivePhoto';
import { moveName } from './moveWords';
import type { EnginePage } from './page';
const K = 'app.components.engines.live27.move.';
type One = { id: string; image: string }; type Said = { uri: string; sec: number; lv: number[] | null };
const row = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, gap: 6 };
const groupName = (g: string): string => (({ Calm: $t(K + 'g_calm', 'Calm'), Hello: $t(K + 'g_hello', 'Hello'), Talk: $t(K + 'g_talk', 'Talk'), Work: $t(K + 'g_work', 'Work'), 'On the move': $t(K + 'g_move', 'On the move'), Party: $t(K + 'g_party', 'Party'), Dance: $t(K + 'g_dance', 'Dance') } as Record<string, string>)[g] ?? g);
const sceneName = (s: Scene): string => ({ 'Say hello': $t(K + 's_hello', 'Say hello'), 'Small talk': $t(K + 's_small', 'Small talk'), 'Business talk': $t(K + 's_business', 'Business talk'), Lesson: $t(K + 's_lesson', 'Lesson'), 'At work': $t(K + 's_work', 'At work'), Party: $t(K + 's_party', 'Party'), 'Festival dance': $t(K + 's_festival', 'Festival dance'), Reel: $t(K + 's_reel', 'Reel') })[s];
export function MovingPeople({ navigation, route }: any) {
  const server = useSession(s => s.apiUrl), ask = route?.params?.who as string | undefined, [got, setGot] = useState<{ people: One[]; moves: string[] } | null>(null), [err, setErr] = useState(''), [n, setN] = useState(0);
  const [who, setWho] = useState(''), [moves, setMoves] = useState<string[]>([]), [line, setLine] = useState(''), [flat, setFlat] = useState(false), [said, setSaid] = useState<Said | null>(null), [at, setAt] = useState<number | null>(null), [note, setNote] = useState('');
  useEffect(() => { let on = true; setErr(''); call<{ people: One[]; moves: string[] }>('GET', '/me/avatar-maker/moves').then(r => { if (!on) return; setGot(r); setWho(w => (r.people.some(p => p.id === w) ? w : r.people.some(p => p.id === ask) ? ask! : r.people[0]?.id ?? '')); setMoves(m => { const l = m.filter(x => r.moves.includes(x)); return l.length ? l : firstMoves(r.moves); }); }).catch(e => { if (on) setErr(e?.message ?? ''); }); return () => { on = false; }; }, [n]);
  const kept = useRef<string | null>(null); const drop = () => { const u = kept.current; kept.current = null; if (u && Platform.OS !== 'web') try { new File(u).delete(); } catch { /* already gone */ } }; useEffect(() => drop, []);      // a recording lives as long as this page
  const rec = useVoiceRecorder(f => { drop(); kept.current = f.uri; const lv = lipsOf(f.loud ?? []); setAt(null); setSaid({ uri: f.uri, sec: f.durationSec, lv }); setNote(lv ? '' : $t(K + 'quiet', 'That was too quiet to follow. Try again, a little nearer.')); }, setNote, VOICE, true);
  if (!got) return err ? <View style={{ gap: S.sm }}><Text style={T.small} accessibilityLiveRegion="polite">{err}</Text><Btn kind="ghost" title={$t(K + 'retry', 'Try again')} onPress={() => setN(x => x + 1)} /></View> : <ListLoading />;
  const one = got.people.find(p => p.id === who), src = (p: One) => ({ uri: server.replace(/\/$/, '') + p.image }); if (!one || !moves.length) return <Text style={T.small}>{$t(K + 'none', 'There is nobody to choose right now.')}</Text>;
  const data = toPage({ who, moves, line, ...(said?.lv ? { lv: said.lv } : {}) });
  return <View style={{ gap: S.md }}>
    {flat ? <View style={{ alignItems: 'center', gap: S.sm }}><Image source={src(one)} style={{ width: 240, height: 240, borderRadius: 18, backgroundColor: C.line }} accessibilityLabel={personSays(one.id)} /><Text style={[T.small, { textAlign: 'center' }]} accessibilityLiveRegion="polite">{$t(K + 'flat', 'This phone cannot show them moving right now, so here is a still picture.')}</Text><Btn small kind="ghost" title={$t(K + 'retry', 'Try again')} onPress={() => setFlat(false)} /></View>
      : <LivePhoto engine="avatarMove" navigation={navigation} stillLow at={said?.lv && at !== null && at > 0 && at < 0.995 ? at : null} real={{ data }} onReady={c => { if (!c.gl) setFlat(true); }} onAct={(k, v) => { if (k === 'gl' && v === false) setFlat(true); }} />}
    <View style={{ gap: 6 }}><Text style={T.h3} accessibilityRole="header">{$t(K + 'who', 'Who')}</Text>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }}>{got.people.map(p => <Pressable key={p.id} onPress={() => setWho(p.id)} accessibilityRole="button" accessibilityState={{ selected: p.id === who }} accessibilityLabel={personSays(p.id)} style={{ borderRadius: 32, borderWidth: 3, borderColor: p.id === who ? C.ink : 'transparent', padding: 1 }}><Image source={src(p)} style={{ width: 54, height: 54, borderRadius: 27, backgroundColor: C.line }} /></Pressable>)}</ScrollView>
      <Text style={[T.small, { color: C.inkSoft }]}>{$t(K + 'nobody', 'Made-up people, drawn in 3D. Nobody here is real.')}</Text></View>
    <Field label={$t(K + 'line', 'What they say')} placeholder={$t(K + 'line_hint', 'Type in Tamil, Hindi, English or another Indian language')} value={line} maxLength={LETTERS} onChangeText={setLine} />
    <View style={{ gap: 6 }}><View style={{ flexDirection: 'row', gap: S.sm }}><Btn small style={{ flex: 1 }} kind="ghost" icon="mic" title={rec.on ? $t(K + 'stop', 'Stop') : said ? $t(K + 'again', 'Record again') : $t(K + 'speak', 'Use my voice')} onPress={() => { setNote(''); if (rec.on) rec.stop(true); else rec.start(); }} />{said && !rec.on ? <Btn small kind="ghost" title={$t(K + 'drop', 'Remove the recording')} onPress={() => { drop(); setSaid(null); setAt(null); setNote(''); }} /> : null}</View>
      {said && !rec.on ? <VoicePlayer key={said.uri} uri={said.uri} me={false} durationSec={said.sec} onAt={setAt} /> : null}
      {note ? <Text style={T.small} accessibilityLiveRegion="polite">{note}</Text> : null}
      <Text style={[T.small, { color: C.inkSoft }]}>{$t(K + 'lips', 'The lips follow your words on this phone. Neither the words nor the recording is sent. A saved clip has no sound yet.')}</Text></View>
    <View style={{ gap: 6 }}><Text style={T.h3} accessibilityRole="header">{$t(K + 'row', 'One after the other')}</Text><View style={row}>{moves.map((m, i) => <Chip key={i + m} label={`${i + 1}. ${moveName(m)}`} active onPress={() => setMoves(l => without(l, i))} />)}</View>
      <Text style={[T.small, { color: C.inkSoft }]}>{moves.length >= MOST ? $t(K + 'full', 'That is the most for one round. Tap one above to take it away.') : $t(K + 'row_how', 'Tap one above to take it away, tap one below to add it.')}</Text></View>
    {scenesOf(got.moves).length ? <View style={{ gap: 6 }}><Text style={T.small}>{$t(K + 'scenes', 'Ready scenes')}</Text><View style={row}>{scenesOf(got.moves).map(s => <Chip key={s} label={sceneName(s)} active={sceneMoves(s, got.moves).join() === moves.join()} onPress={() => setMoves(sceneMoves(s, got.moves))} />)}</View></View> : null}
    {groupsOf(got.moves).map(([g, l]) => <View key={g} style={{ gap: 6 }}><Text style={T.small}>{groupName(g)}</Text><View style={row}>{l.map(m => <Chip key={m} label={moveName(m)} onPress={() => setMoves(x => withMove(x, m))} />)}</View></View>)}
  </View>;
}
export const movePages = (): EnginePage[] => [{ key: 'avatarMove', title: $t(K + 'title', 'Moving 3D people'), sub: $t(K + 'sub', 'They walk, dance and say your words'), icon: 'user', page: MovingPeople }];
