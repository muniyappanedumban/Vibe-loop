// R190 Skyline fonts (owner approved the packages, 12 Dec): Manrope for headings, Plus Jakarta Sans for text. Only the two weights the
// type scale uses are bundled. Loaded at boot only while Skyline is ON; a failure keeps the phone's own font (nothing breaks).
import { Platform } from 'react-native';

let loaded = false;
/** True once both families are ready (always false while Skyline is OFF or on web, where CSS names are used instead). */
export const skyFontsLoaded = () => loaded;

export async function loadSkyFonts(): Promise<boolean> {
  if (loaded || Platform.OS === 'web') return loaded;
  try {
    const Font = require('expo-font');
    const { Manrope_800ExtraBold } = require('@expo-google-fonts/manrope/800ExtraBold');
    const { PlusJakartaSans_500Medium } = require('@expo-google-fonts/plus-jakarta-sans/500Medium');
    await Font.loadAsync({ Manrope: Manrope_800ExtraBold, PlusJakartaSans: PlusJakartaSans_500Medium });
    loaded = true;
  } catch { loaded = false; }
  return loaded;
}

const HEADINGS = new Set(['h1', 'h2', 'h3', 'title', 'display']);
/** Puts the Skyline families on the shared text styles (T, the chat `ct`): headings Manrope, the rest Plus Jakarta Sans.
 *  Does nothing until the files are loaded. A font the person picked in Settings is drawn on top and still wins. */
export function wearSkyFonts(...sets: Record<string, any>[]) {
  if (!loaded) return;
  for (const set of sets) for (const [k, st] of Object.entries(set)) if (st && typeof st === 'object' && typeof st.fontSize === 'number') st.fontFamily = HEADINGS.has(k) ? 'Manrope' : 'PlusJakartaSans';
}
