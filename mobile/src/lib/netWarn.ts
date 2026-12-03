// CAT10K M045.A08 network warning: before a big upload on mobile data, say how big it is and let the person wait for
// Wi-Fi. Asks once per session per choice ("Upload anyway" stops further prompts until the app restarts).
import NetInfo from '@react-native-community/netinfo';
import { confirm } from './dialog';
import { catalogOn, itemId } from './catalog10k';

export const BIG_BYTES = 25 * 1048576;
let allowed = false;
export async function okToUploadNow(bytes: number, app: 'hush' | 'glow'): Promise<boolean> {
  if (allowed || bytes < BIG_BYTES || !catalogOn(itemId(45, 8, 1), app)) return true;
  const st = await NetInfo.fetch().catch(() => null);
  if (!st || st.type !== 'cellular') return true;
  const msg = `This is ${(bytes / 1048576).toFixed(0)} MB on mobile data. Upload now, or cancel and send it on Wi-Fi.`;
  const ok = await confirm({ title: 'Large upload on mobile data', message: msg, ok: 'Upload anyway' }); if (ok) allowed = true;
  return ok;
}
