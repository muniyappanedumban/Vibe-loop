// R190 Skyline: the hook every restyled screen uses. null while features.skyline is OFF (default): the screen keeps
// today's look. ON: the tokens for this module in the person's mode.
import { useSwitch } from '../lib/config';
import { isDark, appearanceMode } from './appearance';
import { Platform } from 'react-native';
import { skyColors, skyGlass, skyFontFamily, SKY_TYPE, SKY_SPACE, SKY_RADIUS, SKY_SHADOW, type SkyModule } from './skyline';

import { skyFontsLoaded } from './skylineFonts';   // true once the font files are loaded at boot (Skyline ON)
import { skyMode } from './skylineMode';

export function useSkyline(module: SkyModule) {
  const on = useSwitch('skyline');
  if (!on) return null;
  const mod = module === 'glow' ? 'social' : 'chat';
  const mode = skyMode(appearanceMode(mod), isDark(mod));   // glass only where the server allowed it (appearance.modes, vibeloop5)
  return { mode, c: skyColors(module, mode), glass: mode === 'glass' ? skyGlass(module) : null, type: SKY_TYPE, space: SKY_SPACE, radius: SKY_RADIUS, shadow: SKY_SHADOW,
    font: { heading: skyFontFamily('heading', Platform.OS, skyFontsLoaded()), body: skyFontFamily('body', Platform.OS, skyFontsLoaded()) } };
}
