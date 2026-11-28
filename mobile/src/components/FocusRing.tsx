// CAT10K M093.A01 focus ring (vibeloop4): on the web app, keyboard users see a clear outline on whatever has focus
// (buttons, links, inputs, switches). Mouse/touch clicks don't show it (:focus-visible). Native apps use the OS focus.
import { useEffect } from 'react';
import { Platform } from 'react-native';
import { useCatalogOn, itemId } from '../lib/catalog10k';

const CSS = `:focus-visible{outline:3px solid #5B4BDB !important;outline-offset:2px !important;border-radius:6px}
[role="button"]:focus-visible,[role="link"]:focus-visible,[role="switch"]:focus-visible,input:focus-visible,textarea:focus-visible{box-shadow:0 0 0 5px rgba(91,75,219,.25) !important}`;

export function FocusRing() {
  const on = useCatalogOn(itemId(93, 1, 1), 'glow');
  useEffect(() => {
    if (Platform.OS !== 'web' || typeof document === 'undefined') return;
    const id = 'vl-focus-ring'; const el = document.getElementById(id);
    if (!on) { el?.remove(); return; }
    if (el) return;
    const s = document.createElement('style'); s.id = id; s.textContent = CSS; document.head.appendChild(s);
  }, [on]);
  return null;
}
