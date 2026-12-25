// Hold to talk on the RAJI page: the person's words, worked out by this phone only (requiresOnDeviceRecognition), put in the box. Nothing is sent until they tap Ask.
import { useEffect, useRef, useState } from 'react';
import { Platform } from 'react-native';
import { permitted } from './pushTry';
import { deafOf, type Deaf } from './speechLang';

const engine = (): any => { if (Platform.OS === 'web') return null; try { const S = require('expo-speech-recognition').ExpoSpeechRecognitionModule; return S?.supportsOnDeviceRecognition?.() ? S : null; } catch { return null; } };
/** onFail: what is missing (lib/hearHelp has the way on), or null when the phone just didn't listen. can: this phone can do it (no button otherwise). Letting go stops the microphone; the last words arrive just after, so the listeners stay until the phone says it has ended. */
export function useHoldToTalk(lang: string, onWords: (t: string) => void, onFail: (why: Deaf | null) => void) {
  const [on, setOn] = useState(false); const [can] = useState(() => engine() !== null);
  const cb = useRef(onWords); cb.current = onWords; const bad = useRef(onFail); bad.current = onFail; const held = useRef(false); const subs = useRef<any[]>([]);
  const clear = () => { subs.current.forEach(x => { try { x.remove(); } catch { /* already gone */ } }); subs.current = []; };
  const down = async () => { const S = engine(); if (!S || held.current) return; held.current = true;
    const yes = await permitted(S).catch(() => false); if (!yes) { held.current = false; bad.current('microphone'); return; }
    if (!held.current) return;      // let go while the phone was asking
    clear();
    subs.current = [S.addListener('result', (e: any) => { const t = String(e?.results?.[0]?.transcript ?? '').trim(); if (e?.isFinal && t) cb.current(t); }),
      S.addListener('end', () => { clear(); held.current = false; setOn(false); }), S.addListener('error', (e: any) => { if (e?.error !== 'no-speech' && e?.error !== 'aborted') bad.current(deafOf(e?.error)); })];
    try { S.start({ lang, interimResults: false, continuous: true, requiresOnDeviceRecognition: true, addsPunctuation: true }); setOn(true); } catch { clear(); held.current = false; bad.current(null); } };
  const up = () => { if (!held.current) return; held.current = false; setOn(false); try { engine()?.stop(); } catch { /* not started */ } };
  useEffect(() => () => { held.current = false; if (subs.current.length) { clear(); try { engine()?.abort(); } catch { /* not started */ } } }, []);
  return { can, on, down, up };
}
