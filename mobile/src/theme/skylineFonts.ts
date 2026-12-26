// R190 Skyline fonts (owner approved the packages, 12 Dec): Manrope for headings, Plus Jakarta Sans for text. Only the two weights the
// type scale uses are bundled. Loaded at boot only while Skyline is ON; a failure keeps the phone's own font (nothing breaks).
import { Platform } from 'react-native';
import { withSkyFont } from './skylineFace';
import { skyFontFamily } from './skyline';
import { loadLetters } from './loopLook';
import { addWebFonts } from './skylineWebFonts';

let loaded = false, bold = false;
/** True once both families are ready (always false while Skyline is OFF); on web: the browser knows where its files are. */
export const skyFontsLoaded = () => loaded;

export async function loadSkyFonts(): Promise<boolean> {
  if (loaded) return loaded;
  await loadLetters();      // the LoopVib letters, only while their switch is on; Skyline's stay loaded behind them
  if (Platform.OS === 'web') return (loaded = addWebFonts());      // the browser fetches each weight when a page first uses it
  try {
    const Font = require('expo-font');
    const { Manrope_800ExtraBold } = require('@expo-google-fonts/manrope/800ExtraBold');
    const { PlusJakartaSans_500Medium } = require('@expo-google-fonts/plus-jakarta-sans/500Medium');
    await Font.loadAsync({ Manrope: Manrope_800ExtraBold, PlusJakartaSans: PlusJakartaSans_500Medium });
    loaded = true;
  } catch { loaded = false; }
  if (loaded && !bold) try {   // the bold face for buttons, names and labels; without it they keep the medium face
    const { PlusJakartaSans_700Bold } = require('@expo-google-fonts/plus-jakarta-sans/700Bold');
    await require('expo-font').loadAsync({ 'PlusJakartaSans-Bold': PlusJakartaSans_700Bold }); bold = true;
  } catch { bold = false; }
  return loaded;
}

let everywhere = false;
/** R190 conform (13 Dec): most screens write their text with their own inline styles, so they showed the phone's font. Called once at boot,
 *  only while Skyline is ON and (on phones) the files are loaded. If React ever stops allowing it, nothing changes and nothing breaks. */
export function skyFontEverywhere() {
  if (everywhere || (Platform.OS !== 'web' && !loaded)) return;
  try {
    const RN = require('react-native'); const isText = (t: unknown) => t === RN.Text || t === RN.TextInput;
    const wrap = (m: any, k: string) => { if (m && typeof m[k] === 'function') m[k] = withSkyFont(m[k], isText, RN.StyleSheet.flatten, Platform.OS, () => bold); };
    const rt = require('react/jsx-runtime'); wrap(rt, 'jsx'); wrap(rt, 'jsxs');
    try { wrap(require('react/jsx-dev-runtime'), 'jsxDEV'); } catch {}
    wrap(require('react'), 'createElement');
    everywhere = true;
  } catch {}
}

const HEADINGS = new Set(['h1', 'h2', 'h3', 'title', 'display']);
/** Puts the Skyline families on the shared text styles (T, the chat `ct`): headings Manrope, the rest Plus Jakarta Sans.
 *  Does nothing until the files are loaded. A font the person picked in Settings is drawn on top and still wins. */
export function wearSkyFonts(...sets: Record<string, any>[]) {
  if (!loaded) return;
  const heading = skyFontFamily('heading', Platform.OS, true), body = skyFontFamily('body', Platform.OS, true);
  for (const set of sets) for (const [k, st] of Object.entries(set)) if (st && typeof st === 'object' && typeof st.fontSize === 'number') st.fontFamily = HEADINGS.has(k) ? heading : body;
}

/** The family for text drawn inside an SVG (charts, boards): the JSX wrap only reaches Text, so browsers drew it in a serif. Undefined = as it was. */
export const svgFace = (): string | undefined => !loaded ? undefined : skyFontFamily('body', Platform.OS, true);
