// Clear sound in a call that is on: the other voice's volume, the own camera's limits, and on the web the own microphone. Every step is optional:
// an older phone or browser that cannot do one keeps the call as it is.
import { Platform } from 'react-native';
import { setStrong } from './soundNative';
import { cameraAsk, micAsk, volumeNow, type SoundCfg, type SoundPrefs } from './clearSound';
import { soundCfg, useSoundPrefs } from './soundPrefs';

export const micNow = () => { setStrong(soundCfg(), useSoundPrefs.getState().p); return micAsk(soundCfg(), useSoundPrefs.getState().p, Platform.OS === 'web'); };
/** Phones only: 1 = as received, 2 = twice (200%). A browser cannot go above normal. level: 0 to 1, how near the person stands (Hangout); not given = as it was. */
export function tuneHeard(stream: any, c: SoundCfg | null, p: SoundPrefs, speaker: boolean, level?: number) {
  if (Platform.OS === 'web' || (!c?.boost && level === undefined)) return;
  for (const t of stream?.getAudioTracks?.() ?? []) try { t._setVolume?.((c?.boost ? volumeNow(c, p, speaker) / 100 : 1) * (level ?? 1)); } catch { /* not on this phone */ }
}
export function tuneMine(stream: any, c: SoundCfg | null, p: SoundPrefs) {
  setStrong(c, p);   // Android: acts on the call that is on
  const ask = micAsk(c, p, true); if (Platform.OS !== 'web' || ask === true) return;
  for (const t of stream?.getAudioTracks?.() ?? []) try { t.applyConstraints?.(ask)?.catch?.(() => {}); } catch { /* not in this browser */ }
}
/** Not for a shared screen: text on a screen needs its own settings. */
export async function tuneCamera(pc: any, c: SoundCfg | null, p: SoundPrefs) {
  const ask = cameraAsk(c, p); if (!ask) return;
  for (const s of pc?.getSenders?.() ?? []) if (s.track?.kind === 'video') try {
    const prm = s.getParameters(); if (!prm.encodings?.length) prm.encodings = [{}];
    prm.encodings.forEach((e: any) => { e.maxBitrate = ask.maxBitrate; }); prm.degradationPreference = ask.keep; await s.setParameters(prm);
  } catch { /* not supported on this platform */ }
}
