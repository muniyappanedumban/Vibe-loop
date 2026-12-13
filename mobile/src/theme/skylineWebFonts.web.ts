// R190 Skyline fonts in the browser. The web build named the two families in CSS but never shipped their files, so every page fell back to the computer's own
// font. Each weight is one file from this site; the browser fetches a weight only when something on the page uses it, and shows the text meanwhile.
import { Asset } from 'expo-asset';

export function addWebFonts(): boolean {
  const D: any = (globalThis as any).document, Face: any = (globalThis as any).FontFace; if (!D?.fonts || !Face) return false;
  const files: [string, string, any][] = [
    ['Manrope', '700', require('@expo-google-fonts/manrope/700Bold').Manrope_700Bold], ['Manrope', '800', require('@expo-google-fonts/manrope/800ExtraBold').Manrope_800ExtraBold],
    ['Plus Jakarta Sans', '500', require('@expo-google-fonts/plus-jakarta-sans/500Medium').PlusJakartaSans_500Medium], ['Plus Jakarta Sans', '600', require('@expo-google-fonts/plus-jakarta-sans/600SemiBold').PlusJakartaSans_600SemiBold],
    ['Plus Jakarta Sans', '700', require('@expo-google-fonts/plus-jakarta-sans/700Bold').PlusJakartaSans_700Bold], ['Plus Jakarta Sans', '800', require('@expo-google-fonts/plus-jakarta-sans/800ExtraBold').PlusJakartaSans_800ExtraBold]];
  try { for (const [family, weight, file] of files) D.fonts.add(new Face(family, `url("${Asset.fromModule(file).uri}")`, { weight, display: 'swap' }));
    const css = D.createElement('style'); css.textContent = `svg{font-family:"Plus Jakarta Sans",system-ui,sans-serif}`; D.head.appendChild(css);      // text inside drawings (games, charts) fell back to a serif
    return true; } catch { return false; }
}
