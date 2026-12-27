import { Platform } from 'react-native';
/** For a pressable area with buttons inside it: on an iPhone VoiceOver reads such an area as one item and the buttons can't be reached. Android and the web reach them anyway. */
export const HOLDS: { accessible?: boolean } = Platform.OS === 'ios' ? { accessible: false } : {};
/** Is something that can be pressed or typed in written inside? Looks through what is given to a card or a line, not into finished parts. */
export function tapsInside(node: any): boolean {
  if (Array.isArray(node)) return node.some(tapsInside);
  const p = node?.props; if (!p) return false;
  return typeof p.onPress === 'function' || typeof p.onChange === 'function' || typeof p.onValueChange === 'function' || typeof p.onChangeText === 'function' || tapsInside(p.children) || tapsInside(p.right);
}
