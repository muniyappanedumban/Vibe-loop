import { Platform } from 'react-native';
/** For a pressable area with buttons inside it: on an iPhone VoiceOver reads such an area as one item and the buttons can't be reached. Android and the web reach them anyway. */
export const HOLDS: { accessible?: boolean } = Platform.OS === 'ios' ? { accessible: false } : {};
export { tapsInside } from './tapsInside';
