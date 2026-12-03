/** Curated 045: a clear ring on whatever the keyboard is on, in the web app. features.focusRing (OFF). Two colours, so it shows on light and dark; inside the edge, so nothing cuts it off. */
import { Platform } from 'react-native';
import { useConfig } from './config';
const CSS = ':focus-visible:not(input):not(textarea):not([tabindex="-1"]){outline:3px solid #1d4ed8!important;outline-offset:-3px!important;box-shadow:inset 0 0 0 5px #fff!important}';
export function startFocusRing(): (() => void) | undefined {
  const doc = Platform.OS === 'web' ? (globalThis as any).document : null; if (!doc) return;
  const el = doc.createElement('style'); doc.head.appendChild(el);
  const set = () => { const css = (useConfig.getState().cfg.features as any)?.focusRing === true ? CSS : ''; if (el.textContent !== css) el.textContent = css; };
  set(); const off = useConfig.subscribe(set); return () => { off(); el.remove(); };
}
