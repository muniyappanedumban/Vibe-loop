// Admin > Screen switches > Buttons, for this website: a button whose words the admin switched off isn't shown. app-config `buttons`.AdsWebsite =
// { [English words]: false }; the server never sends a must-have button. Only the way in is hidden; the feature's own switch closes the server.
import { plainText, type PlainList } from './plainNames.ts';
const tidy = (s: string) => s.replace(/\s+/g, ' ').trim();
export function offWords(cfg: { buttons?: Record<string, Record<string, boolean>> } | null | undefined, names?: PlainList | null): Set<string> {
  const b = cfg?.buttons?.AdsWebsite ?? {}; const w = Object.keys(b).filter(k => b[k] === false).map(tidy);
  return new Set(names ? [...w, ...w.map(x => plainText(x, names))] : w);
}
export const isOffButton = (off: Set<string>, label: string | null, text: string | null) => off.has(tidy(label || text || ''));
let off = new Set<string>(); let watching = false;
const run = () => document.querySelectorAll<HTMLButtonElement>('button').forEach(b => {
  const hide = off.size > 0 && isOffButton(off, b.getAttribute('aria-label'), b.textContent);
  if (hide !== b.hasAttribute('data-off')) { b.toggleAttribute('data-off', hide); b.style.setProperty('display', hide ? 'none' : '', hide ? 'important' : ''); } });
export function applyButtons(cfg: Parameters<typeof offWords>[0], names?: PlainList | null) {
  off = offWords(cfg, names); if (!off.size && !watching) return; run();
  if (!watching) { watching = true; new MutationObserver(run).observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ['aria-label'] }); }
}
