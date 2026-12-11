// R190 Skyline: the hook every restyled screen uses. null while features.skyline is OFF (default): the screen keeps
// today's look. ON: the tokens for this module in the person's mode.
import { useConfig, useSwitch } from '../lib/config';
import { useStore } from '../store/useStore';
import { isDark } from './appearance';
import { skyColors, skyGlass, SKY_TYPE, SKY_SPACE, SKY_RADIUS, SKY_SHADOW, SKY_FONT, type SkyModule } from './skyline';
import { skyMode } from './skylineMode';

export function useSkyline(module: SkyModule) {
  const on = useSwitch('skyline');
  const allowed = useConfig(s => (s.cfg as any).skyline?.modes);
  const chosen = useStore(s => (s.settings as any)?.skylineMode);
  if (!on) return null;
  const mode = skyMode(allowed, chosen, isDark(module === 'glow' ? 'social' : 'chat'));
  return { mode, c: skyColors(module, mode), glass: mode === 'glass' ? skyGlass(module) : null, type: SKY_TYPE, space: SKY_SPACE, radius: SKY_RADIUS, shadow: SKY_SHADOW, font: SKY_FONT };
}
