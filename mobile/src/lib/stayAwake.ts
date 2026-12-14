// Keeps the screen on while a page needs it (drive alerts: the phone would lock and fall silent). The module is part of the app's framework;
// on the web, or where it is missing, nothing happens.
import { Platform } from 'react-native';
import { requireOptionalNativeModule } from 'expo';
const N: any = Platform.OS === 'web' ? null : requireOptionalNativeModule('ExpoKeepAwake');
export const stayAwake = (on: boolean, tag = 'loopvib') => { try { Promise.resolve(on ? N?.activate(tag) : N?.deactivate(tag)).catch(() => {}); } catch { /* the screen follows the phone's own setting */ } };
