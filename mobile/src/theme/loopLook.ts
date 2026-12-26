// The LoopVib look (owner's package, step 56): the same Skyline screens with the new colours and corners (features.loopLook), and the Anek letters
// (features.loopLetters). Both OFF by default and each on its own. What is on is kept on the phone and put on before the first screen, like Skyline.
// The letters come from our own server once, only the file for the person's language; until they are here the usual letters stay.
import { Platform } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { wearLook } from './skyline';
import { wearLetters } from './skylineFace';
import { scriptOf, sameLook, readLook, type LoopLook } from './loopRules';

const KEY = 'vl.loopLook';
const file = (l: LoopLook, w: 500 | 700) => `anek-${l.script}-${w}`;
const url = (l: LoopLook, w: 500 | 700) => `${l.from}/text-styles/files/${file(l, w)}.ttf`;
let worn: LoopLook = readLook(null);

/** Before the first screen: the colours, and which letters are waiting. */
export async function loadLoopLook(): Promise<void> {
  try { worn = readLook(await AsyncStorage.getItem(KEY)); } catch { worn = readLook(null); }
  wearLook(worn.look);
}
const kept = (l: LoopLook, w: 500 | 700) => { const { File, Directory, Paths } = require('expo-file-system'); const dir = new Directory(Paths.document, 'letters'); if (!dir.exists) dir.create(); return new File(dir, `${file(l, w)}.ttf`); };
/** Puts the letters on. A missing or broken file leaves the usual letters. */
export async function loadLetters(): Promise<boolean> {
  if (!worn.letters) return false;
  try {
    if (Platform.OS === 'web') {
      const D: any = (globalThis as any).document, Face: any = (globalThis as any).FontFace; if (!D?.fonts || !Face) return false;
      for (const [w, range] of [[500, '100 599'], [700, '600 900']] as const) D.fonts.add(new Face('LoopVib Anek', `url("${url(worn, w)}")`, { weight: range, display: 'swap' }));
    } else {
      const a = kept(worn, 500), b = kept(worn, 700); if (!a.exists || !a.size || !b.exists || !b.size) return false;
      await require('expo-font').loadAsync({ Anek: { uri: a.uri }, 'Anek-Bold': { uri: b.uri } });
    }
    wearLetters(true); return true;
  } catch { wearLetters(false); return false; }
}
/** New settings came: if the look changed, fetch what it needs, keep it, and say that the app has to start again once. */
export async function syncLoopLook(features: Record<string, unknown> | undefined, lang: string, from: string): Promise<boolean> {
  const next: LoopLook = { look: features?.loopLook === true, letters: features?.loopLetters === true, script: scriptOf(lang), from };
  const was = await AsyncStorage.getItem(KEY).then(readLook, () => readLook(null));
  if (sameLook(was, next)) return false;
  if (next.letters && Platform.OS !== 'web') {
    const { File } = require('expo-file-system');
    try { for (const w of [500, 700] as const) { const f = kept(next, w); if (f.exists && f.size) continue; if (f.exists) f.delete(); await File.downloadFileAsync(url(next, w), f); } }
    catch { next.letters = false; if (sameLook(was, next)) return false; }      // no network: the colours alone now, the letters at the next start
  }
  await AsyncStorage.setItem(KEY, JSON.stringify(next));
  return true;
}
