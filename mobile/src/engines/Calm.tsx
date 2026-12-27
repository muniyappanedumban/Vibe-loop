// Calm sounds (features.calmSounds, OFF; owner yes 26 Dec 2026): twelve sounds one mixes for sleep, work or prayer. The phone makes every sound itself (calm.ts), so nothing is loaded and no song is used.
// Three arcs round a drawing show how loud it is; the dark page for the night shows only the time and tonight's real moon. The admin chooses the sounds and the longest time.
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { usePageWindow } from '../lib/pageWidth';
import { Animated, AppState, Platform, Pressable, Text, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import Svg, { Circle, Path } from 'react-native-svg';
import { useAudioPlayer } from 'expo-audio';
import { encodeBase64 } from 'tweetnacl-util';
import { t as $t, useFeature } from '../lib/config';
import { buzz } from '../lib/comfort';
import { confirm } from '../lib/dialog';
import { MoModal, useReduceMotion } from '../lib/motion';
import { claimSound, releaseSound, useScreenFocused } from '../lib/oneSound';
import { postOnce } from '../lib/postOnce';
import { saveFile } from '../lib/savePng';
import { audio } from '../lib/sound';
import { stayAwake } from '../lib/stayAwake';
import { uploadMedia } from '../lib/uploads';
import { Btn, Card, Chip } from '../components/UI';
import { Icon } from '../components/Icon';
import { Head, line, Note, Page, useDo, wrap } from '../ideas/kit';
import { DUR, EASE } from '../theme/motionTokens';
import { C, S, T, vfs } from '../theme/tokens';
import { moonFace } from './astro';
import { allowed, fade, MIXES, mixdown, nextLevel, render, sameMix, SOUNDS, STEPS_UP, timers, type Calm, type Mix, type MixName } from './calmRules';
import { CALM_INK, CalmArt } from './calmArt';
import { useChoice, useMost } from './choice';
import { wavOf } from './core';
import { useKept } from './keep';
import { moonShape } from './skyRules';

const K = 'app.engines.Calm.', EVERY: string[] = [...SOUNDS]; const tick = () => new Promise<void>(r => setTimeout(r, 0));
const nameOf = (k: Calm): string => ({ rain: $t(K + 'rain', 'Rain'), tin: $t(K + 'tin', 'Tin roof'), sea: $t(K + 'sea', 'Sea'), river: $t(K + 'river', 'River'), wind: $t(K + 'wind', 'Wind'), night: $t(K + 'night', 'Night'), birds: $t(K + 'birds', 'Birds'), bells: $t(K + 'bells', 'Bells'), tanpura: $t(K + 'tanpura', 'Tanpura'), fire: $t(K + 'fire', 'Fire'), market: $t(K + 'market', 'Market'), train: $t(K + 'train', 'Train') })[k];
const mixName = (k: MixName): string => ({ monsoon: $t(K + 'm_monsoon', 'Monsoon night'), temple: $t(K + 'm_temple', 'Temple morning'), beach: $t(K + 'm_beach', 'By the sea'), sleeper: $t(K + 'm_sleeper', 'Night train'), study: $t(K + 'm_study', 'Quiet study'), village: $t(K + 'm_village', 'Village evening') })[k];
export const timeLeft = (ms: number) => { const m = Math.max(1, Math.ceil(ms / 60_000)); return m < 60 ? $t(K + 'min', '{n} min').replace('{n}', String(m)) : m % 60 ? $t(K + 'h_min', '{h} h {n} min').replace('{h}', String(Math.floor(m / 60))).replace('{n}', String(m % 60)) : $t(K + 'h', '{h} h').replace('{h}', String(m / 60)); };

const files = new Map<Calm, Promise<string>>();
/** The sound's file: worked out once, kept with the phone's temporary files. */
function fileOf(k: Calm): Promise<string> {
  const have = files.get(k); if (have) return have; const make = (async () => {
    if (Platform.OS === 'web') return URL.createObjectURL(new Blob([wavOf(await render(k, tick)) as any], { type: 'audio/wav' }));
    const { File, Paths } = require('expo-file-system'); const f = new File(Paths.cache, `calm-1-${k}.wav`); if (!f.exists || !f.size) await f.write(wavOf(await render(k, tick))); return f.uri as string;
  })(); files.set(k, make); make.catch(() => files.delete(k)); return make;
}
function Voice({ uri, v }: { uri: string; v: number }) {
  const p = useAudioPlayer(uri); useEffect(() => { let here = true; try { p.loop = true; } catch { /* the page is closing */ } audio.playback().then(() => { if (here) p.play(); }).catch(() => {}); return () => { here = false; }; }, [p]);
  useEffect(() => { try { p.volume = v; } catch { /* the page is closing */ } }, [p, v]); return null;
}

/** One sound: a tap makes it louder in three steps, then quiet again. */
function Tile({ k, v, size, busy, onPress, beat }: { k: Calm; v: number; size: number; busy: boolean; onPress: () => void; beat: Animated.Value }) {
  const [a, b] = CALM_INK[k], on = v > 0, step = STEPS_UP.indexOf(v as any), d = size - 14, r = size / 2 - 3, arc = (2 * Math.PI * r) / 3;
  return <Pressable accessibilityRole="button" accessibilityState={{ selected: on, busy }} accessibilityLabel={`${nameOf(k)}. ${on ? $t(K + 'level', 'Loudness {n} of 3').replace('{n}', String(step)) : $t(K + 'off', 'Off')}`} onPress={onPress} style={{ width: size, alignItems: 'center', gap: 4, paddingVertical: 4 }}>
    <View style={{ width: size, height: size, alignItems: 'center', justifyContent: 'center' }}>
      <Svg width={size} height={size} style={{ position: 'absolute' }}>{[0, 1, 2].map(i => <Circle key={i} cx={size / 2} cy={size / 2} r={r} stroke={i < step ? a : C.line} strokeWidth={i < step ? 4 : 2.5} strokeLinecap="round" fill="none" strokeDasharray={`${arc - 9} ${2 * Math.PI * r - arc + 9}`} rotation={-90 + i * 120 + 4} origin={`${size / 2}, ${size / 2}`} />)}</Svg>
      <Animated.View style={{ width: d - 6, height: d - 6, borderRadius: d, overflow: 'hidden', opacity: on ? 1 : 0.5, transform: [{ scale: on ? beat.interpolate({ inputRange: [0, 1], outputRange: [1, 0.95] }) : 1 }] }}><LinearGradient colors={on ? [b, a] : [a, a]} start={{ x: 0.1, y: 0 }} end={{ x: 0.8, y: 1 }} style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}><CalmArt k={k} size={Math.round(d * 0.62)} /></LinearGradient></Animated.View></View>
    <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={[T.small, { fontWeight: on ? '800' : '600', color: on ? C.ink : C.inkSoft }]}>{busy ? $t(K + 'wait', 'One moment…') : nameOf(k)}</Text></Pressable>;
}

/** For the bed at night: black, the time, how long it still plays, and the moon as it is tonight. */
function DarkPage({ left, onClose }: { left: number | null; onClose: () => void }) {
  const [now, setNow] = useState(() => new Date()), rm = useReduceMotion(), b = useRef(new Animated.Value(0)).current, last = useRef(0), f = useMemo(() => moonFace(Date.now()), []);
  useEffect(() => { const t = setInterval(() => setNow(new Date()), 10_000); return () => clearInterval(t); }, []);
  useEffect(() => { if (rm) return; const a = Animated.loop(Animated.sequence([Animated.timing(b, { toValue: 1, duration: DUR.ambient, easing: EASE.wave, useNativeDriver: true }), Animated.timing(b, { toValue: 0, duration: DUR.ambient, easing: EASE.wave, useNativeDriver: true })])); a.start(); return () => a.stop(); }, [rm, b]);
  const tap = () => { const t = Date.now(); if (t - last.current < 450) onClose(); last.current = t; };
  return <MoModal visible animationType="fade" onRequestClose={onClose} statusBarTranslucent><Pressable accessibilityRole="button" accessibilityLabel={$t(K + 'dark_back', 'Dark page. Tap twice to come back.')} onPress={tap} onAccessibilityTap={onClose} style={{ flex: 1, backgroundColor: '#000', alignItems: 'center', justifyContent: 'center', gap: 26 }}>
    <Animated.View style={{ opacity: b.interpolate({ inputRange: [0, 1], outputRange: [0.5, 0.85] }) }}><Svg width={96} height={96} viewBox="-50 -50 100 100"><Circle r={42} fill="#0D0D12" /><Path d={moonShape(42, Math.max(0.03, f.lit), f.grows)} fill="#8E8A78" rotation={f.grows ? 40 : -40} /></Svg></Animated.View>
    <Text style={{ color: '#6E6A60', fontSize: vfs(54), fontWeight: '300', fontVariant: ['tabular-nums'] }}>{`${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`}</Text>
    <Text style={{ color: '#5A574F', fontSize: vfs(14), textAlign: 'center' }}>{left === null ? '' : $t(K + 'still', 'Plays for {t} more').replace('{t}', timeLeft(left))}{'\n'}{$t(K + 'twice', 'Tap twice to come back')}</Text></Pressable></MoModal>;
}

const readMixes = (raw: any): { last: Mix; mine: Mix[] } => ({ last: allowed(raw?.last ?? {}, EVERY), mine: (Array.isArray(raw?.mine) ? raw.mine : []).slice(0, 6).map((m: any) => allowed(m ?? {}, EVERY)).filter((m: Mix) => Object.keys(m).length) });
export function CalmSounds() {
  const may = useChoice('calmSounds', EVERY), hours = useMost('calmHours', 8), list = useMemo(() => SOUNDS.filter(k => may.includes(k)), [may]); const { width } = usePageWindow(), rm = useReduceMotion(), audioPosts = useFeature('audioPosts'); const { run, busy, toast, show } = useDo();
  const [kept, keep] = useKept('calm', { last: {}, mine: [] } as { last: Mix; mine: Mix[] }, readMixes), mix = useMemo(() => allowed(kept.last, may), [kept.last, may]); const [on, setOn] = useState(false), [uris, setUris] = useState<Partial<Record<Calm, string>>>({}), [making, setMaking] = useState<Calm | null>(null), [min, setMin] = useState(60), [end, setEnd] = useState(0), [now, setNow] = useState(Date.now()), [dark, setDark] = useState(false);
  const active = list.filter(k => (mix[k] ?? 0) > 0), empty = !active.length, times = useMemo(() => timers(hours), [hours]), left = on ? Math.max(0, end - now) : null, beat = useRef(new Animated.Value(0)).current;
  const owner = useRef({ stop: () => {} }), stop = useCallback(() => { setOn(false); setDark(false); releaseSound(owner.current); }, []); owner.current.stop = stop;
  const start = (m = min) => { if (empty) return show($t(K + 'empty', 'Tap a sound first.')); claimSound(owner.current); const t = Date.now(); setNow(t); setEnd(t + Math.min(m, times[times.length - 1]) * 60_000); setOn(true); };
  const here = useScreenFocused(); useEffect(() => { if (!here) stop(); }, [here, stop]); useEffect(() => { const a = AppState.addEventListener('change', s => { if (s === 'background') stop(); }); return () => { a.remove(); releaseSound(owner.current); }; }, [stop]);
  useEffect(() => { stayAwake(on, 'calm'); return () => stayAwake(false, 'calm'); }, [on]);
  useEffect(() => { if (!on) return; const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t); }, [on]); useEffect(() => { if (on && left === 0) stop(); }, [on, left, stop]); useEffect(() => { if (on && empty) stop(); }, [on, empty, stop]);
  // the sounds that are wanted and not made yet, one after another
  useEffect(() => { if (!on) return; const k = active.find(x => !uris[x]); if (!k) { setMaking(null); return; } let live = true; setMaking(k); fileOf(k).then(u => { if (live) setUris(x => ({ ...x, [k]: u })); }).catch(() => { if (!live) return; setMaking(null); keep(x => ({ ...x, last: { ...x.last, [k]: 0 } })); show($t(K + 'no_sound', 'This sound could not be made here.'), 'err'); }); return () => { live = false; }; }, [on, active.join(), uris]);
  useEffect(() => { if (!on || rm) { beat.setValue(0); return; } const a = Animated.loop(Animated.sequence([Animated.timing(beat, { toValue: 1, duration: DUR.breath, easing: EASE.wave, useNativeDriver: true }), Animated.timing(beat, { toValue: 0, duration: DUR.breath, easing: EASE.wave, useNativeDriver: true })])); a.start(); return () => a.stop(); }, [on, rm, beat]);
  const set = (m: Mix) => keep(x => ({ ...x, last: m })), flip = (k: Calm) => { buzz(); const v = nextLevel(mix[k]); set({ ...mix, [k]: v }); if (v && !on && empty) { claimSound(owner.current); const t = Date.now(); setNow(t); setEnd(t + min * 60_000); setOn(true); } };
  const room = Math.min(width, 560) - 2 * S.lg - 2 * S.md, cols = room >= 300 ? 4 : 3, size = Math.floor((room - (cols - 1) * 6) / cols), loud = fade(left);
  const whole = async () => { const parts: { one: Float32Array; v: number }[] = []; for (const k of active) parts.push({ one: await render(k, tick), v: mix[k]! }); await tick(); return wavOf(mixdown(parts, 60)); }, title = active.map(nameOf).join(', ');
  const save = () => run(async () => { if (await saveFile(encodeBase64(await whole()), 'my-calm-sound', 'wav', 'audio/wav')) show($t(K + 'saved', 'One minute of your mix is saved')); });
  const post = () => run(async () => {
    if (!(await confirm({ title: $t(K + 'post_q', 'Post this mix?'), message: $t(K + 'post_w', 'Everybody can hear one minute of it in Glow and on the LoopVib website.'), ok: $t(K + 'post', 'Post it') }))) return; const bytes = await whole(); let uri: string;
    if (Platform.OS === 'web') uri = URL.createObjectURL(new Blob([bytes as any], { type: 'audio/wav' })); else { const { File, Paths } = require('expo-file-system'); const f = new File(Paths.cache, 'calm-post.wav'); await f.write(bytes); uri = f.uri; }
    const up = await uploadMedia(uri, 'audio/wav', 'my-calm-sound.wav'); await postOnce({ kind: 'audio', text: `${$t(K + 'post_t', 'My calm sound, made in LoopVib')}: ${title}`, mediaUrl: up.url }, `calm ${JSON.stringify(mix)}`); show($t(K + 'posted', 'Your mix is posted')); });
  const mine = kept.mine.map(m => allowed(m, may)).filter(m => Object.keys(m).length), known = mine.some(m => sameMix(m, mix)) || (Object.keys(MIXES) as MixName[]).some(m => sameMix(MIXES[m], mix));
  return <Page title={$t(K + 'title', 'Calm sounds')} sub={$t(K + 'sub', 'Your own quiet, for sleep or work')} toast={toast}>
    {on ? active.filter(k => uris[k]).map(k => <Voice key={k} uri={uris[k]!} v={mix[k]! * loud} />) : null}{dark && on ? <DarkPage left={left} onClose={() => setDark(false)} /> : null}
    <LinearGradient colors={['#141A3C', '#25305F', '#2F5C6B']} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ borderRadius: 24, padding: S.md, gap: S.md }}>
      <View style={[line, { gap: S.md }]}><Pressable accessibilityRole="button" accessibilityLabel={on ? $t(K + 'stop', 'Stop') : $t(K + 'play', 'Play')} onPress={() => (on ? stop() : start())} style={{ width: 68, height: 68, borderRadius: 34, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(255,255,255,0.16)', borderWidth: 1.5, borderColor: 'rgba(255,255,255,0.5)' }}><Icon name={on ? 'pause' : 'play'} size={28} color="#fff" /></Pressable>
        <View style={{ flex: 1, minWidth: 0 }}><Text style={{ color: '#fff', fontWeight: '800', fontSize: vfs(17) }}>{empty ? $t(K + 'choose', 'Tap a sound to begin') : title}</Text><Text accessibilityLiveRegion="polite" style={{ color: 'rgba(255,255,255,0.86)', fontSize: vfs(13), marginTop: 2 }}>{making && on ? $t(K + 'making', 'Your phone is making the sound…') : left !== null ? $t(K + 'still', 'Plays for {t} more').replace('{t}', timeLeft(left)) : $t(K + 'made', 'Made on this phone. Uses no data.')}</Text></View></View>
      <View style={wrap}>{times.map(m => <Pressable key={m} accessibilityRole="radio" accessibilityState={{ selected: min === m }} onPress={() => { setMin(m); if (on) { const t = Date.now(); setNow(t); setEnd(t + m * 60_000); } }} style={{ minHeight: 44, justifyContent: 'center', paddingHorizontal: 14, borderRadius: 22, backgroundColor: min === m ? '#fff' : 'rgba(255,255,255,0.14)' }}><Text style={{ fontWeight: '700', fontSize: vfs(13), color: min === m ? '#1B2350' : '#fff' }}>{timeLeft(m * 60_000)}</Text></Pressable>)}</View></LinearGradient>
    <Card><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{list.map(k => <Tile key={k} k={k} v={mix[k] ?? 0} size={size} busy={on && making === k} onPress={() => flip(k)} beat={beat} />)}</View></Card>
    <Card style={{ gap: S.sm }}><Head>{$t(K + 'ready', 'Ready mixes')}</Head><View style={wrap}>{(Object.keys(MIXES) as MixName[]).filter(m => Object.keys(MIXES[m]).every(k => may.includes(k))).map(m => <Chip key={m} label={mixName(m)} active={sameMix(MIXES[m], mix)} onPress={() => { set(MIXES[m]); if (!on) { claimSound(owner.current); const t = Date.now(); setNow(t); setEnd(t + min * 60_000); setOn(true); } }} />)}
      {mine.map((m, i) => <Chip key={'m' + i} icon="heart" label={$t(K + 'mine', 'My mix {n}').replace('{n}', String(i + 1))} active={sameMix(m, mix)} onPress={() => set(m)} />)}</View>
      {!empty && !known && mine.length < 6 ? <Btn small kind="ghost" icon="heart" title={$t(K + 'keep', 'Keep this mix')} style={{ alignSelf: 'flex-start' }} onPress={() => { keep(x => ({ ...x, mine: [...x.mine, mix] })); show($t(K + 'kept', 'Kept on this phone')); }} /> : null}{mine.some(m => sameMix(m, mix)) ? <Btn small kind="ghost" icon="trash" title={$t(K + 'drop', 'Remove my mix')} style={{ alignSelf: 'flex-start' }} onPress={() => keep(x => ({ ...x, mine: x.mine.filter(m => !sameMix(allowed(m, may), mix)) }))} /> : null}</Card>
    <Card style={{ gap: S.sm }}><Btn icon="star" title={$t(K + 'dark', 'Dark page for the night')} disabled={!on} onPress={() => setDark(true)} /><Note>{$t(K + 'awake', 'The sound plays while this page is open. The dark page keeps it playing and hardly lights the room; put the phone on its charger for a whole night.')}</Note>
      <View style={wrap}>{audioPosts ? <Btn small kind="ghost" icon="music" title={$t(K + 'post', 'Post it')} disabled={busy || empty} onPress={post} /> : null}<Btn small kind="ghost" icon="download" title={busy ? $t(K + 'wait', 'One moment…') : $t(K + 'save', 'Save the sound')} disabled={busy || empty} onPress={save} /></View></Card>
  </Page>;
}
