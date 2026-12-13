// R190 Skyline glass (tab vibeloop4): a frosted panel from the glass tokens. Web: CSS backdrop blur. iOS/Android: GlassBlur (expo-blur,
// owner OK 12 Dec) drawn behind the panel's content; the panel clips it (overflow hidden). Pure (tested).
import { Platform } from 'react-native';
import type { SkyGlass } from './skyline';

export function glassCard(g: SkyGlass, web = Platform.OS === 'web'): Record<string, unknown> {
  return { backgroundColor: g.fill, borderColor: g.line, borderWidth: 1, shadowOpacity: 0, overflow: 'hidden',
    ...(web ? { backdropFilter: `blur(${g.blur}px)`, WebkitBackdropFilter: `blur(${g.blur}px)` } : {}) };
}
