// R190 Skyline: which mode a person sees. Pure (tested). The admin says which modes are on (cfg.skyline.modes, from
// Admin · Appearance, vibeloop5); the person picks among those (settings.skylineMode); otherwise the phone's light/dark.
// Glass is never shown unless the admin switched it on.
import type { SkyMode } from './skyline';

export const SKY_MODES: readonly SkyMode[] = ['light', 'dark', 'glass'];

export function skyMode(allowed: unknown, chosen: unknown, phoneDark: boolean): SkyMode {
  const on = (Array.isArray(allowed) ? allowed : ['light', 'dark']).filter((m): m is SkyMode => SKY_MODES.includes(m as SkyMode));
  if (typeof chosen === 'string' && on.includes(chosen as SkyMode)) return chosen as SkyMode;
  const phone: SkyMode = phoneDark ? 'dark' : 'light';
  if (on.includes(phone)) return phone;
  return on[0] ?? 'light';
}
