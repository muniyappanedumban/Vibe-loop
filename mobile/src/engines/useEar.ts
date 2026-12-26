// Listening through the microphone while a page is open (singing lessons, sound alerts). The sound arrives in small pieces, each is turned into a few numbers and forgotten: nothing is written, kept or sent.
// It stops by itself when one leaves the page, when the app goes away or when a hidden chat is covered. A phone with an older app says so instead of failing.
import { useCallback, useEffect, useRef, useState } from 'react';
import { AppState, Platform } from 'react-native';
import { AudioModule, useAudioStream } from 'expo-audio';
import { useCovered } from '../components/VaultGate';
import { t as $t } from '../lib/config';
import { micHold } from '../lib/micHold';
import { claimSound, releaseSound, useScreenFocused } from '../lib/oneSound';
import { offInSettings } from '../lib/permission';
import { audio } from '../lib/sound';
import { HEAR_RATE, pieces, samples } from './hear';

const K = 'app.engines.useEar.';
export const canHear = Platform.OS !== 'web' && typeof (AudioModule as any)?.AudioStream === 'function';
export const cantHear = () => Platform.OS === 'web' ? $t(K + 'web', 'This works in the LoopVib app on your phone.') : $t(K + 'old', 'This needs the newest LoopVib app. Update it and open this page again.');
/** Only where canHear is true. `onPiece` gets `size` numbers, a new piece every `hop`. */
export function useEar(size: number, hop: number, onPiece: (x: Float32Array) => void) {
  const [on, setOn] = useState(false), [said, setSaid] = useState(''), now = useRef(onPiece); now.current = onPiece; const feed = useRef<(d: ArrayLike<number>, rate: number) => void>(() => {});
  const { stream } = useAudioStream({ sampleRate: HEAR_RATE, channels: 1, encoding: 'float32', onBuffer: b => feed.current(samples(b.data), b.sampleRate) }), [mic] = useState(() => micHold({ begin: audio.beginRecording, end: audio.endRecording })), me = useRef({ stop: () => {} });
  const stop = useCallback(() => { try { stream.stop(); } catch { /* not running */ } mic.release(); releaseSound(me.current); setOn(false); }, [stream, mic]);
  useEffect(() => { mic.enter(); return () => { try { stream.stop(); } catch { /* gone */ } mic.leave(); releaseSound(me.current); }; }, [mic, stream]);
  const here = useScreenFocused(), covered = useCovered(); useEffect(() => { if (!here || covered) stop(); }, [here, covered, stop]);
  useEffect(() => { const a = AppState.addEventListener('change', s => { if (s === 'background') stop(); }); return () => a.remove(); }, [stop]);
  const start = useCallback(async (): Promise<boolean> => {
    setSaid(''); try {
      let p = await AudioModule.getRecordingPermissionsAsync(); if (!p.granted) p = await AudioModule.requestRecordingPermissionsAsync(); if (mic.left()) return false; if (!p.granted) { if (!p.canAskAgain) offInSettings('mic'); setSaid($t(K + 'no_mic', 'The microphone is off for LoopVib. Switch it on in the phone settings.')); return false; }
      claimSound(me.current); if (!(await mic.take())) return false; feed.current = pieces(size, hop, x => now.current(x)); await stream.start(); if (mic.left()) { stream.stop(); return false; } setOn(true); return true;
    } catch { mic.release(); setSaid($t(K + 'busy', 'The microphone could not be opened. Is a call running?')); return false; }
  }, [stream, mic, size, hop]);
  return { on, start, stop, said };
}
