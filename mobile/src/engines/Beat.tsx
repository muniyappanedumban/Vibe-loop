// Beat maker (features.beatMaker, OFF; owner yes 26 Dec 2026): taps on a grid make an original loop. The phone makes every sound itself (core.ts), nothing is recorded or taken from a song.
// In a chat a beat travels as eight characters: the other phone plays it, and can change it and send it back.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { usePageWindow } from '../lib/pageWidth';
import { Animated, Easing, Platform, Pressable, Text, View } from 'react-native';
import { useAudioPlayer } from 'expo-audio';
import { encodeBase64 } from 'tweetnacl-util';
import { t as $t, useFeature } from '../lib/config';
import { buzz } from '../lib/comfort';
import { confirm } from '../lib/dialog';
import { openRoute } from '../lib/guard';
import { useReduceMotion } from '../lib/motion';
import { useOneSound } from '../lib/oneSound';
import { postOnce } from '../lib/postOnce';
import { saveFile } from '../lib/savePng';
import { audio } from '../lib/sound';
import { uploadMedia } from '../lib/uploads';
import { Btn, Card, Chip } from '../components/UI';
import { Icon } from '../components/Icon';
import { withVault } from '../components/VaultGate';
import { CC } from '../chat/theme';
import { chat } from '../chat/useChat';
import { line, Page, useDo, wrap } from '../ideas/kit';
import { C, S, T, vfs } from '../theme/tokens';
import { beatIsEmpty, beatToken, beatWav, copyBeat, MOODS, newBeat, parseEngine, STEPS, TRACKS, type Beat, type BeatMood } from './core';
import { SendTo } from './SendTo';

const K = 'app.engines.Beat.'; const ROUNDS = 4;
/** One colour for each sound: strong enough beside white and on a dark bubble. */
export const INKS = ['#6A4DFF', '#E8472B', '#D98A00', '#1286A8'] as const;
const names = () => [$t(K + 'drum', 'Drum'), $t(K + 'tabla', 'Tabla'), $t(K + 'shaker', 'Shaker'), $t(K + 'flute', 'Flute')];
const oneRound = (b: Beat) => STEPS * 30_000 / b.bpm;      // in milliseconds
/** The sound file of a beat, made once and kept with the phone's temporary files. */
async function fileOf(b: Beat): Promise<string> {
  const bytes = () => beatWav(b, ROUNDS); if (Platform.OS === 'web') return URL.createObjectURL(new Blob([bytes() as any], { type: 'audio/wav' }));
  const { File, Paths } = require('expo-file-system'); const f = new File(Paths.cache, `${beatToken(b).replace(/[^a-z0-9]+/g, '-')}.wav`); if (!f.exists || !f.size) await f.write(bytes()); return f.uri;
}
/** Plays one file round and round until it is taken away. One sound at a time in the whole app, and none behind another page. */
function Loop({ uri, onPlay, onStop }: { uri: string; onPlay: (at: number) => void; onStop: () => void }) {
  const p = useAudioPlayer(uri, { updateInterval: 250 }), tell = useRef({ onPlay, onStop }); tell.current = { onPlay, onStop }; useOneSound(p);
  useEffect(() => {      // asked of this player itself: a changed beat brings a new player, whose first words are "not playing yet"
    let here = true, heard = false; try { p.loop = true; } catch { /* the page is closing */ }
    const sub = p.addListener('playbackStatusUpdate', st => { if (!here) return; if (st.playing) { if (!heard) { heard = true; tell.current.onPlay(st.currentTime || 0); } } else if (heard && !st.isBuffering && !st.didJustFinish) { heard = false; tell.current.onStop(); } });
    audio.playback().then(() => { if (here) p.play(); }).catch(() => { if (here) tell.current.onStop(); }); return () => { here = false; sub.remove(); };
  }, [p]);
  return null;
}
/** Starts and stops a beat; `sweep` runs from 0 to 1 with every round, on the phone's own animation thread. */
function usePlay(b: Beat, say: (m: string) => void) {
  const [on, setOn] = useState(false), [uri, setUri] = useState<string | null>(null), rm = useReduceMotion(); const sweep = useRef(new Animated.Value(0)).current, run = useRef<Animated.CompositeAnimation | null>(null), key = beatToken(b), empty = beatIsEmpty(b);
  const halt = useCallback(() => { run.current?.stop(); run.current = null; sweep.setValue(0); }, [sweep]); const stop = useCallback(() => { setOn(false); setUri(null); halt(); }, [halt]);
  // a changed square is heard a moment later, so a quick run of taps makes one new sound and not five
  useEffect(() => { if (!on) return; if (empty) return stop(); let live = true; const t = setTimeout(() => { fileOf(b).then(u => { if (live) setUri(u); }).catch(() => { if (live) { stop(); say($t(K + 'no_sound', 'The sound could not be made here.')); } }); }, uri ? 220 : 0); return () => { live = false; clearTimeout(t); }; }, [on, key]);
  useEffect(() => halt, [halt]);
  const started = useCallback((at: number) => { halt(); if (rm) return; const ms = oneRound(b), from = (at * 1000 % ms) / ms; sweep.setValue(from);
    const all = Animated.timing(sweep, { toValue: 1, duration: ms * (1 - from), easing: Easing.linear, useNativeDriver: true }); run.current = all;
    all.start(({ finished }) => { if (!finished) return; sweep.setValue(0); run.current = Animated.loop(Animated.timing(sweep, { toValue: 1, duration: ms, easing: Easing.linear, useNativeDriver: true })); run.current.start(); }); }, [key, rm, halt]);
  return { on, sweep, toggle: () => (on ? stop() : empty ? say($t(K + 'empty', 'Tap a few squares first.')) : setOn(true)), stop, sound: on && uri ? <Loop uri={uri} onPlay={started} onStop={stop} /> : null };
}

/** A beat in a chat: play it, or change it and send it back. */
export function BeatCard({ beat, me, convId }: { beat: Beat; me: boolean; convId?: string }) {
  const [no, setNo] = useState(''), p = usePlay(beat, setNo), rm = useReduceMotion(); const ink = me ? '#fff' : CC.ink, soft = me ? 'rgba(255,255,255,.28)' : CC.line, W = 156, cell = W / STEPS;
  return <View style={{ width: 216 }}>{p.sound}
    <View style={[line, { gap: 12 }]}>
      <Pressable accessibilityRole="button" accessibilityLabel={p.on ? $t(K + 'stop', 'Stop') : $t(K + 'play', 'Play the beat')} onPress={() => { buzz(); p.toggle(); }} style={{ width: 48, height: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center', backgroundColor: me ? 'rgba(255,255,255,.22)' : CC.tealSoft }}><Icon name={p.on ? 'pause' : 'play'} size={20} color={me ? '#fff' : CC.teal} /></Pressable>
      <View style={{ width: W, overflow: 'hidden' }} importantForAccessibility="no-hide-descendants" accessibilityElementsHidden>
        {beat.grid.map((r, i) => <View key={i} style={{ flexDirection: 'row' }}>{r.map((x, j) => <View key={j} style={{ width: cell, height: 15, alignItems: 'center', justifyContent: 'center' }}><View style={{ width: x ? 13 : 5, height: x ? 13 : 5, borderRadius: 7, backgroundColor: x ? (me ? '#fff' : INKS[i]) : soft }} /></View>)}</View>)}
        {p.on && !rm ? <Animated.View pointerEvents="none" style={{ position: 'absolute', top: 0, bottom: 0, left: 0, width: 3, borderRadius: 2, backgroundColor: ink, transform: [{ translateX: p.sweep.interpolate({ inputRange: [0, 1], outputRange: [0, W] }) }] }} /> : null}</View></View>
    {no ? <Text style={[T.small, { color: ink }]}>{no}</Text> : null}
    <Pressable accessibilityRole="button" onPress={() => { p.stop(); openRoute('BeatMaker', { convId, beat: beatToken(beat) }); }} style={{ minHeight: 44, justifyContent: 'center' }}><Text style={{ fontSize: vfs(14), fontWeight: '700', color: me ? '#fff' : CC.teal, textDecorationLine: 'underline' }}>{$t(K + 'change', 'Change it and send it back')}</Text></Pressable></View>;
}

const SPEEDS = [78, 104, 132] as const;
// It can send into one chat, so the cover of a locked chat comes first.
export const BeatMaker = withVault('BeatMaker', BeatMakerScreen);
function BeatMakerScreen({ route, navigation }: any) {
  const convId: string | undefined = route?.params?.convId; const [beat, setBeat] = useState<Beat>(() => { const c = parseEngine(route?.params?.beat); return copyBeat(c?.t === 'beat' ? c.beat : MOODS.happy); });
  const { run, busy, toast, show } = useDo(), p = usePlay(beat, m => show(m, 'err')), [pick, setPick] = useState(false), rm = useReduceMotion(), audioPosts = useFeature('audioPosts'); const { width } = usePageWindow();
  const label = 58, cell = Math.floor((Math.min(width, 520) - 2 * S.lg - 2 * S.md - label) / STEPS), W = cell * STEPS, all = names(), empty = beatIsEmpty(beat);
  const flip = (i: number, j: number) => { buzz(); setBeat(b => { const n = copyBeat(b); n.grid[i][j] = !n.grid[i][j]; return n; }); };
  const moods: [BeatMood, string][] = [['happy', $t(K + 'happy', 'Happy')], ['calm', $t(K + 'calm', 'Calm')], ['festival', $t(K + 'festival', 'Festival')]]; const speeds = [$t(K + 'slow', 'Slow'), $t(K + 'middle', 'Medium'), $t(K + 'fast', 'Fast')];
  const save = () => run(async () => { if (await saveFile(encodeBase64(beatWav(beat, ROUNDS)), 'my-beat', 'wav', 'audio/wav')) show($t(K + 'saved', 'Sound saved')); });
  const post = () => run(async () => {
    if (!(await confirm({ title: $t(K + 'post_q', 'Post this beat?'), message: $t(K + 'post_w', 'Everybody can hear it in Glow and on the LoopVib website.'), ok: $t(K + 'post', 'Post it') }))) return;
    const uri = await fileOf(beat), up = await uploadMedia(uri, 'audio/wav', 'my-beat.wav'); await postOnce({ kind: 'audio', text: $t(K + 'post_t', 'My own beat, made in LoopVib'), mediaUrl: up.url }, `beat ${beatToken(beat)}`); show($t(K + 'posted', 'Your beat is posted')); });
  return <Page title={$t(K + 'title', 'Beat maker')} sub={$t(K + 'sub', 'Tap the squares and listen')} toast={toast}>{p.sound}
    <Card style={{ gap: S.sm }}>
      <View>{TRACKS.map((_, i) => <View key={i} style={{ flexDirection: 'row', alignItems: 'center' }}><Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.7} style={[T.small, { width: label, paddingRight: 6, fontWeight: '700', color: C.ink }]}>{all[i]}</Text>
        {beat.grid[i].map((x, j) => <Pressable key={j} accessibilityRole="switch" accessibilityState={{ checked: x }} accessibilityLabel={$t(K + 'square', '{sound}, square {n}').replace('{sound}', all[i]).replace('{n}', String(j + 1))} onPress={() => flip(i, j)} style={{ width: cell, height: 48, padding: 2 }}>
          <View style={{ flex: 1, borderRadius: 10, backgroundColor: x ? INKS[i] : j % 2 ? C.track : C.violetSoft, borderWidth: 1, borderColor: x ? INKS[i] : C.line }} /></Pressable>)}</View>)}
        {p.on && !rm ? <Animated.View pointerEvents="none" style={{ position: 'absolute', top: 0, bottom: 0, left: label, width: 4, borderRadius: 2, backgroundColor: C.ink, opacity: 0.55, transform: [{ translateX: p.sweep.interpolate({ inputRange: [0, 1], outputRange: [0, W] }) }] }} /> : null}</View>
      <Btn icon={p.on ? 'pause' : 'play'} title={p.on ? $t(K + 'stop', 'Stop') : $t(K + 'play', 'Play the beat')} onPress={p.toggle} />
      <View style={wrap}>{SPEEDS.map((v, i) => <Chip key={v} label={speeds[i]} active={Math.abs(beat.bpm - v) < 13} onPress={() => setBeat(b => ({ ...copyBeat(b), bpm: v }))} />)}</View></Card>
    <Card style={{ gap: S.sm }}><Text style={T.small}>{$t(K + 'start', 'Start from a ready beat, then change it.')}</Text>
      <View style={wrap}>{moods.map(([m, n]) => <Chip key={m} icon="music" label={n} active={beatToken(beat) === beatToken(MOODS[m])} onPress={() => setBeat(copyBeat(MOODS[m]))} />)}<Chip icon="wand" label={$t(K + 'surprise', 'Surprise me')} onPress={() => setBeat(b => newBeat(b.bpm))} /><Chip label={$t(K + 'clear', 'Empty')} onPress={() => setBeat(b => ({ bpm: b.bpm, grid: b.grid.map(r => r.map(() => false)) }))} /></View></Card>
    <Card style={{ gap: S.sm }}><View style={wrap}>
      {convId ? <Btn small icon="send" title={$t(K + 'send_here', 'Send in the chat')} disabled={busy || empty} onPress={() => run(async () => { await chat.sendWords(convId, beatToken(beat)); p.stop(); navigation.goBack(); })} />
        : <Btn small icon="send" title={$t(K + 'send', 'Send to a friend')} disabled={busy || empty} onPress={() => setPick(x => !x)} />}
      {audioPosts ? <Btn small kind="ghost" icon="music" title={$t(K + 'post', 'Post it')} disabled={busy || empty} onPress={post} /> : null}<Btn small kind="ghost" icon="download" title={$t(K + 'save', 'Save the sound')} disabled={busy || empty} onPress={save} /></View>
      {pick && !empty ? <SendTo words={beatToken(beat)} onDone={to => { setPick(false); show(to); }} /> : null}
      <Text style={T.small}>{$t(K + 'own', 'Every sound is made on this phone, so the beat is your own.')}</Text></Card>
  </Page>;
}
