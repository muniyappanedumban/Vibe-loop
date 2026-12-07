/** Curated 045: a clear ring on whatever the keyboard is on, in the web app. features.focusRing (OFF). Two colours, so it shows on light and dark.
 *  Drawn over the item's own content (a bubble inside would cover an outline) and inside its edge, so nothing cuts it off. */
import { Platform } from 'react-native';
import { useConfig } from './config';
const AT = ':focus-visible:not(input):not(textarea):not(video):not(iframe):not([tabindex="-1"])';
const THICK = AT + ':not([data-thin])';   // a text link, or a button as low as its words: the ring goes around it, not over the words
const CSS = `${THICK}{outline:none!important}${THICK}::after{content:"";position:absolute;top:0;right:0;bottom:0;left:0;z-index:9999;pointer-events:none;border:3px solid #1d4ed8;border-radius:inherit;box-shadow:inset 0 0 0 2px #fff}[data-thin]:focus-visible{outline:3px solid #1d4ed8!important;outline-offset:2px!important}video:focus-visible,iframe:focus-visible{outline:3px solid #1d4ed8!important;outline-offset:-3px!important}`;   // these two can't have an ::after
export function startFocusRing(): (() => void) | undefined {
  const doc = Platform.OS === 'web' ? (globalThis as any).document : null; if (!doc) return;
  const el = doc.createElement('style'); doc.head.appendChild(el);
  const set = () => { const css = (useConfig.getState().cfg.features as any)?.focusRing === true ? CSS : ''; if (el.textContent !== css) el.textContent = css; };
  const seen = (e: any) => { const x = e.target; if (!el.textContent || !x?.matches?.(AT)) return;
    x.toggleAttribute('data-thin', (globalThis as any).getComputedStyle(x).display === 'inline' || x.offsetHeight < 28); x.scrollIntoView({ block: 'nearest', inline: 'nearest' }); };   // an item half off the edge
  doc.addEventListener('focusin', seen); set(); const off = useConfig.subscribe(set);
  return () => { off(); doc.removeEventListener('focusin', seen); el.remove(); };
}
