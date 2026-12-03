// Short sounds for the games, made for VibeLoop (assets/sounds). features.gameSounds (OFF) and the person's own switch. Whether an iPhone on silent plays them follows lib/audioSession.
import { useEffect, useRef, useState } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { createAudioPlayer, type AudioPlayer } from 'expo-audio';
import { useConfig } from '../lib/config';
import { rose, type Cue } from '../lib/gameCues';

const FILE: Record<Cue, number> = { move: require('../../assets/sounds/move.wav'), hit: require('../../assets/sounds/hit.wav'), dice: require('../../assets/sounds/dice.wav'), point: require('../../assets/sounds/point.wav'), out: require('../../assets/sounds/out.wav'), win: require('../../assets/sounds/win.wav') };
const KEY = 'vl.gameSounds'; let mine = true; const subs = new Set<(v: boolean) => void>();
AsyncStorage.getItem(KEY).then(v => { if (v === '0') { mine = false; subs.forEach(f => f(false)); } }).catch(() => {});
export const gameSoundsOn = (features: unknown) => (features as Record<string, unknown>).gameSounds === true;
/** The person's own switch, on this phone. */
export function useMySounds(): [boolean, (v: boolean) => void] {
  const [v, set] = useState(mine); useEffect(() => { subs.add(set); set(mine); return () => { subs.delete(set); }; }, []);
  return [v, n => { mine = n; subs.forEach(f => f(n)); AsyncStorage.setItem(KEY, n ? '1' : '0').catch(() => {}); }];
}
/** cues: a sound and a number; the sound plays when its number goes up (the last one listed wins). Nothing plays in the first second, while a game under way is being drawn: give the component the game's id as its key. */
export function GameSound({ cues }: { cues: [Cue, number][] }) {
  const on = useConfig(s => gameSoundsOn(s.cfg.features)); const [my] = useMySounds(); const was = useRef<number[] | null>(null); const since = useRef(Date.now()); const players = useRef<Partial<Record<Cue, AudioPlayer>>>({});
  useEffect(() => () => { for (const p of Object.values(players.current)) try { p?.remove(); } catch {} players.current = {}; }, []);
  const now = cues.map(c => c[1]);
  useEffect(() => {
    const cue = rose(was.current, cues); was.current = now; if (!cue || !on || !my || Date.now() - since.current < 1000) return;
    try { const p = (players.current[cue] ??= createAudioPlayer(FILE[cue])); p.volume = 0.6; p.seekTo(0).catch(() => {}); p.play(); } catch {}   // a sound never stops a game
  }, [now.join()]);
  return null;
}
