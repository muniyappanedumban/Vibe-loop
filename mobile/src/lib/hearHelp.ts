// The phone can't hear the person: say what is missing, and offer the one step that helps. Before this, "Listening" stayed on the screen for ever on a phone without that language
// (26 Dec). Hearing stays on the phone: the language comes from the phone's own maker, and no sound is sent.
import { Linking, Platform } from 'react-native';
import { t as $t } from './config';
import { confirm, notify } from './dialog';
import { gotLang, langName, wayOn, type Deaf } from './speechLang';

const K = 'app.lib.hearHelp.';
let asking = false;      // one question at a time, however often the phone reports it
/** True: the phone can hear this language now, so listening may start again. */
export async function helpHear(why: Deaf, lang: string): Promise<boolean> {
  if (asking) return false; asking = true;
  try {
    const type = $t(K + 'type', 'I’ll type');
    if (why === 'microphone') { if (await confirm({ title: $t(K + 'mic', 'The microphone is off for LoopVib'), message: $t(K + 'mic_how', 'Allow it in your phone’s settings, then come back here.'), ok: $t(K + 'settings', 'Open phone settings'), cancel: type })) Linking.openSettings().catch(() => {}); return false; }
    const say = (s: string) => s.replace('{lang}', langName(lang) ?? $t(K + 'this', 'this language')); const title = say($t(K + 'lang', 'This phone can’t hear {lang} yet')), way = wayOn(Platform.OS, Number(Platform.Version));
    if (way === 'type') { await notify(title, $t(K + 'other', 'You can type, or choose another language to speak.')); return false; }
    if (way === 'settings') { await notify(title, say($t(K + 'iphone', 'On your iPhone open Settings, General, Keyboard. Turn on Dictation and add {lang}.'))); return false; }
    if (!(await confirm({ title, message: $t(K + 'get_why', 'Your phone can download it once. Your voice still stays on this phone.'), ok: say($t(K + 'get', 'Download {lang}')), cancel: type }))) return false;
    const r = gotLang(await require('expo-speech-recognition').ExpoSpeechRecognitionModule.androidTriggerOfflineModelDownload({ locale: lang }).then((x: any) => x?.status).catch(() => null));
    if (r === 'ready') return true;
    await notify(r === 'soon' ? say($t(K + 'soon', 'Your phone is getting {lang}')) : $t(K + 'failed', 'The download didn’t start'), r === 'soon' ? $t(K + 'soon_how', 'Try again in a few minutes. Until then you can type.') : $t(K + 'other', 'You can type, or choose another language to speak.'));
    return false;
  } finally { asking = false; }
}
