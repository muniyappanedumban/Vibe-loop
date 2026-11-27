// Flick sound preference (P0 audio fix): one app-wide mute state, remembered across launches.
// Default is sound ON for Flicks (full-screen, one at a time); feed cards stay muted until opened.
import { useEffect, useState } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';

const KEY = 'vl.flickMuted';
let muted = false; let loaded = false; const subs = new Set<(m: boolean) => void>();
AsyncStorage.getItem(KEY).then(v => { loaded = true; if (v != null) { muted = v === '1'; subs.forEach(f => f(muted)); } }).catch(() => { loaded = true; });

export function setFlickMuted(m: boolean) { muted = m; subs.forEach(f => f(m)); AsyncStorage.setItem(KEY, m ? '1' : '0').catch(() => {}); }
export function useFlickMuted(): [boolean, (m: boolean) => void] {
  const [m, setM] = useState(muted);
  useEffect(() => { subs.add(setM); setM(muted); return () => { subs.delete(setM); }; }, []);
  return [m, setFlickMuted];
}
let modeSet = false;
/** Play through the speaker even when an iPhone's ring/silent switch is on; Android ignores this. */
export async function ensurePlaybackMode() {
  if (modeSet) return; modeSet = true;
  try { const { setAudioModeAsync } = require('expo-audio'); await setAudioModeAsync({ playsInSilentMode: true, allowsRecording: false }); } catch { modeSet = false; }
}
export const _soundLoaded = () => loaded;
