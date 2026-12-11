// R190 Skyline glass (tab vibeloop4): a frosted panel from the glass tokens. Web gets a real backdrop blur (CSS); iOS/Android show the
// translucent fill and border only until a blur package is approved (expo-blur is not installed). Pure (tested).
import { Platform } from 'react-native';
import type { SkyGlass } from './skyline';

export function glassCard(g: SkyGlass, web = Platform.OS === 'web'): Record<string, unknown> {
  return { backgroundColor: g.fill, borderColor: g.line, borderWidth: 1, shadowOpacity: 0,
    ...(web ? { backdropFilter: `blur(${g.blur}px)`, WebkitBackdropFilter: `blur(${g.blur}px)` } : {}) };
}
