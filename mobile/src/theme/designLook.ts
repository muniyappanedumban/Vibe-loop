// R108: what makes the four designs look different beyond colour. Applied by shared parts (Card), so every screen follows.
// No design on (today's look) = no change at all. Stage: deep floating cards; Tiles: flat bold tiles; Aura: frosted glass.
import type { ViewStyle } from 'react-native';
import type { DesignName } from './designs';
export function cardLook(d: DesignName | null | undefined, dark: boolean): ViewStyle | null {
  if (d === 'stage') return { borderWidth: 0, borderRadius: 28, shadowColor: '#070A1A', shadowOpacity: dark ? 0.5 : 0.16, shadowRadius: 22, shadowOffset: { width: 0, height: 12 }, elevation: 6 };
  if (d === 'tiles') return { borderWidth: 0, borderRadius: 22, shadowOpacity: 0, elevation: 0 };
  if (d === 'aura') return { borderWidth: 1, borderRadius: 30, borderColor: dark ? 'rgba(255,255,255,0.17)' : 'rgba(255,255,255,0.85)', backgroundColor: dark ? 'rgba(255,255,255,0.08)' : 'rgba(255,255,255,0.62)', shadowColor: '#1B2A7A', shadowOpacity: dark ? 0 : 0.08, shadowRadius: 18, shadowOffset: { width: 0, height: 8 } };
  if (d === 'saffron') return { borderWidth: 1.5, borderRadius: 8, borderColor: dark ? '#3A2A1C' : '#EADBC8', shadowOpacity: 0, elevation: 0 };
  if (d === 'clean') return { borderWidth: 1, borderRadius: 16, borderColor: dark ? '#2A303A' : '#E5E7EB', shadowOpacity: 0, elevation: 0 };
  if (d === 'midnight') return { borderWidth: 1, borderRadius: 24, borderColor: dark ? '#222A45' : '#D6DCEB', shadowColor: '#0E7490', shadowOpacity: dark ? 0.35 : 0.1, shadowRadius: 16, shadowOffset: { width: 0, height: 6 } };
  return null;
}
