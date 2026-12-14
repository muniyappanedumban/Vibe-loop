// On-phone voice-note transcription (owner decision 13, L1579; features.phoneTranscripts, OFF; expo-speech-recognition).
// The voice note is turned into text on this phone with the phone's own recogniser, set to on-device only: the audio is not
// sent to LoopVib or anyone else for this. Where the phone can't (web, no on-device model for the language), the caller
// falls back to the server transcript (features.voiceTranscripts) or says so.
import { permitted } from './pushTry';
import { Platform } from 'react-native';

import { bestOf, type PhoneText } from './phoneTranscriptCore';
export { bestOf, type PhoneText };
let busy = false;
export async function canOnPhone(lang: string): Promise<boolean> {
  if (Platform.OS === 'web') return false;
  try { const { ExpoSpeechRecognitionModule: S } = require('expo-speech-recognition'); if (!S?.supportsOnDeviceRecognition?.()) return false;
    const l = await S.getSupportedLocales?.({}); return !l || !Array.isArray(l.installedLocales) || l.installedLocales.length === 0 || l.installedLocales.some((x: string) => x.toLowerCase().startsWith(lang.slice(0, 2).toLowerCase()));
  } catch { return false; }
}
/** Downloads the note to the phone's cache, recognises it on-device, deletes the copy. One at a time. */
export async function transcribeOnPhone(url: string, lang = 'en-IN'): Promise<PhoneText> {
  if (busy) throw new Error('Another voice note is being transcribed');
  const { ExpoSpeechRecognitionModule: S } = require('expo-speech-recognition');
  if (!await permitted(S)) throw new Error('Speech recognition permission was not given');
  const F: any = await import('expo-file-system/legacy'); busy = true;
  const to = F.cacheDirectory + `vn-${Date.now()}.m4a`;
  try {
    const out = await F.downloadAsync(url, to); if (!out || (out.status && out.status >= 400)) throw new Error('The voice note did not download');
    return await new Promise<PhoneText>((ok, no) => {
      let last: PhoneText | null = null; const subs: any[] = [];
      const done = (f: () => void) => { subs.forEach(s => { try { s.remove(); } catch {} }); f(); };
      subs.push(S.addListener('result', (e: any) => { const b = bestOf(e?.results); if (b && e?.isFinal) last = b; }));
      subs.push(S.addListener('error', (e: any) => done(() => (e?.error === 'no-speech' ? ok({ text: '', confidence: null }) : no(new Error(e?.message || 'Transcription failed'))))));
      subs.push(S.addListener('end', () => done(() => ok(last ?? { text: '', confidence: null }))));
      S.start({ lang, interimResults: false, requiresOnDeviceRecognition: true, addsPunctuation: true, audioSource: { uri: out.uri } });
    });
  } finally { busy = false; F.deleteAsync(to, { idempotent: true }).catch(() => {}); }
}
