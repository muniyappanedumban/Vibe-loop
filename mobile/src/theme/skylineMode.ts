// R190 Skyline: which mode a person sees. Pure (tested). The server (Admin · Appearance, vibeloop5) sends the allowed modes in
// appearance.modes per module, with "glass" only where Skyline is on, and the person's appearance mode is one of them. So:
// glass when they chose glass; otherwise light or dark as their appearance resolves on the phone.
import type { SkyMode } from './skyline';

export function skyMode(appearanceMode: unknown, phoneDark: boolean): SkyMode {
  if (appearanceMode === 'glass') return 'glass';
  return phoneDark ? 'dark' : 'light';
}
