// CAT10K M045.A08 network warning: before a big upload on mobile data, say how big it is and let the person wait for
// Wi-Fi. Asks once per session per choice ("Upload anyway" stops further prompts until the app restarts).
import NetInfo from '@react-native-community/netinfo';
import { Alert, Platform } from 'react-native';
import { catalogOn, itemId } from './catalog10k';

export const BIG_BYTES = 25 * 1048576;
let allowed = false;
export async function okToUploadNow(bytes: number, app: 'hush' | 'glow'): Promise<boolean> {
  if (allowed || bytes < BIG_BYTES || !catalogOn(itemId(45, 8, 1), app)) return true;
  const st = await NetInfo.fetch().catch(() => null);
  if (!st || st.type !== 'cellular') return true;
  const msg = `This is ${(bytes / 1048576).toFixed(0)} MB on mobile data. Upload now, or cancel and send it on Wi-Fi.`;
  if (Platform.OS === 'web') { const ok = !!(globalThis as any).confirm?.(msg); if (ok) allowed = true; return ok; }
  return new Promise(res => Alert.alert('Large upload on mobile data', msg, [{ text: 'Cancel', style: 'cancel', onPress: () => res(false) }, { text: 'Upload anyway', onPress: () => { allowed = true; res(true); } }], { cancelable: true, onDismiss: () => res(false) }));
}
