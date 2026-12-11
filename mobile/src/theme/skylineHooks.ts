// R190 Skyline: the hook every restyled screen uses. null while features.skyline is OFF (default): the screen keeps
// today's look. ON: the tokens for this module in the person's mode.
import { useConfig, useSwitch } from '../lib/config';
import { useStore } from '../store/useStore';
import { isDark } from './appearance';
import { Platform } from 'react-native';
import { skyColors, skyGlass, skyFontFamily, SKY_TYPE, SKY_SPACE, SKY_RADIUS, SKY_SHADOW, type SkyModule } from './skyline';

/** True once the Skyline font files are loaded (fonts need the owner's yes to add the packages; until then: the phone's font). */
export const SKY_FONTS_LOADED = false;
import { skyMode } from './skylineMode';

export function useSkyline(module: SkyModule) {
  const on = useSwitch('skyline');
  const allowed = useConfig(s => (s.cfg as any).skyline?.modes);
  const chosen = useStore(s => (s.settings as any)?.skylineMode);
  if (!on) return null;
  const mode = skyMode(allowed, chosen, isDark(module === 'glow' ? 'social' : 'chat'));
  return { mode, c: skyColors(module, mode), glass: mode === 'glass' ? skyGlass(module) : null, type: SKY_TYPE, space: SKY_SPACE, radius: SKY_RADIUS, shadow: SKY_SHADOW,
    font: { heading: skyFontFamily('heading', Platform.OS, SKY_FONTS_LOADED), body: skyFontFamily('body', Platform.OS, SKY_FONTS_LOADED) } };
}
