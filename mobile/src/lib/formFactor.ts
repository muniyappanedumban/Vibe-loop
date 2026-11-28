/* Multi-device layout (vlq #353). One build runs on phones, tablets (iPad / Android tablets), Android TV, and desktop
   browsers (Expo web). Screens read the form factor here instead of guessing from width in many places. */
import { Platform, useWindowDimensions } from 'react-native';

export type FormFactor = 'phone' | 'tablet' | 'tv' | 'desktop';

export function formFactorOf(w: number, h: number): FormFactor {
  if ((Platform as any).isTV) return 'tv';
  const short = Math.min(w, h);
  if (Platform.OS === 'web') return w >= 1024 ? 'desktop' : short >= 600 ? 'tablet' : 'phone';
  return short >= 600 ? 'tablet' : 'phone';
}

/** Readable content width: phones use the full screen; bigger screens get a centred column so text and cards
 *  don't stretch across a laptop, tablet or TV. TV also gets larger tap/focus targets and type. */
export function layoutFor(f: FormFactor, w: number) {
  const col = f === 'phone' ? w : f === 'tablet' ? Math.min(w, 760) : f === 'desktop' ? Math.min(w, 960) : Math.min(w, 1280);
  return { formFactor: f, contentWidth: col, columns: f === 'phone' ? 1 : f === 'tablet' ? 2 : 3,
    scale: f === 'tv' ? 1.5 : 1, minTarget: f === 'tv' ? 64 : 44, twoPane: f !== 'phone' && w >= 900 };
}

export function useLayout() {
  const { width, height } = useWindowDimensions();
  return layoutFor(formFactorOf(width, height), width);
}
