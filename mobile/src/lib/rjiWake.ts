// "Hello RAJI" listener (audit row 13; features.rjiWakeWord, OFF; the person's own opt-in in RAJI settings; expo-speech-recognition).
// It uses the phone's own recogniser set to on-device only, so no audio leaves the phone for this, and it runs only while LoopVib is open
// and in front. It stops on low battery, when the app goes to the background and when the screen that asked for it closes. It never listens
// with the screen off: this package gives no background service, and none is claimed. Nothing is kept: only the words after the wake word
// are handed to the caller.
import { useEffect, useRef, useState } from 'react';
import { AppState, Platform } from 'react-native';
import { useConfig } from './config';
import { lowBatteryNow, onBatteryChange } from './lowBattery';
import { afterWake, mayListen } from './rjiWakeCore';
import { permitted } from './pushTry';

export type WakeState = 'off' | 'listening' | 'unavailable';
export function useWakeWord(o: { optedIn: boolean; micOn: boolean; words: string[]; lang: string; onWake: (said: string) => void }): WakeState {
  const cfg = useConfig(x => x.cfg); const adminOn = (cfg.features as any)?.rjiWakeWord === true && (cfg.features as any)?.rji === true;
  const [active, setActive] = useState(AppState.currentState === 'active'); const [low, setLow] = useState(lowBatteryNow(cfg)); const [state, setState] = useState<WakeState>('off');
  const cb = useRef(o.onWake); cb.current = o.onWake;
  useEffect(() => { const a = AppState.addEventListener('change', s => setActive(s === 'active')); const b = onBatteryChange(() => setLow(lowBatteryNow(cfg))); return () => { a.remove(); b(); }; }, [cfg]);
  const go = mayListen({ adminOn, optedIn: o.optedIn, micOn: o.micOn, appActive: active, batteryLow: low }); const words = o.words.join('|');
  useEffect(() => {
    if (!go || Platform.OS === 'web') { setState('off'); return; }
    let S: any; let stopped = false; const subs: any[] = []; let again: any = null;
    try { S = require('expo-speech-recognition').ExpoSpeechRecognitionModule; } catch { S = null; }
    if (!S?.supportsOnDeviceRecognition?.()) { setState('unavailable'); return; }
    const start = () => { if (stopped) return; try { S.start({ lang: o.lang, interimResults: true, continuous: true, requiresOnDeviceRecognition: true, addsPunctuation: false }); setState('listening'); } catch { setState('unavailable'); } };
    subs.push(S.addListener('result', (e: any) => { const said = afterWake(String(e?.results?.[0]?.transcript ?? ''), o.words); if (said !== null && e?.isFinal) cb.current(said); }));
    subs.push(S.addListener('end', () => { if (!stopped) again = setTimeout(start, 600); }));      // the recogniser ends after a pause: start again while allowed
    subs.push(S.addListener('error', (e: any) => { if (e?.error === 'not-allowed' || e?.error === 'service-not-allowed' || e?.error === 'language-not-supported') { stopped = true; setState('unavailable'); } }));
    permitted(S).then(yes => { if (yes) start(); else setState('unavailable'); }).catch(() => setState('unavailable'));
    return () => { stopped = true; if (again) clearTimeout(again); subs.forEach(s => { try { s.remove(); } catch {} }); try { S.abort(); } catch {} setState('off'); };
  }, [go, o.lang, words]);      // eslint-disable-line react-hooks/exhaustive-deps
  return state;
}
