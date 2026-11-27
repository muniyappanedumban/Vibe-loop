// A stable, random install id (not a hardware id): lets the server count devices separately from accounts and apply
// "once per device" rules (Promotion Centre §05/§16). Stored on the device only; reset by reinstalling.
import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';

let cached: string | null = null;
const rnd = () => 'dv_' + Array.from({ length: 24 }, () => Math.floor(Math.random() * 16).toString(16)).join('');
export async function deviceId(): Promise<string> {
  if (cached) return cached;
  try {
    if (Platform.OS === 'web') { const ls = (globalThis as any).localStorage; cached = ls?.getItem('vl.device') || rnd(); ls?.setItem('vl.device', cached); return cached!; }
    cached = (await SecureStore.getItemAsync('vl.device')) || rnd(); await SecureStore.setItemAsync('vl.device', cached);
  } catch { cached = cached || rnd(); }
  return cached!;
}
export const platform = () => (Platform.OS === 'ios' ? 'ios' : Platform.OS === 'android' ? 'android' : 'web');
