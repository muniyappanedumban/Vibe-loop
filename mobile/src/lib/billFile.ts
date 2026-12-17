// The bill as a file on this phone: opened or saved, shared, or given to a chat. It is fetched with the person's own sign-in, and the copy made for sharing or sending is deleted after use.
import { Platform, Share } from 'react-native';
import { useSession } from './api';
import { downloadFile } from './downloadPdf';
import { toGallery } from './gallery';
import { t as $t } from './config';
import { billName, billPath, billWay, type Format } from './bills';
import { chat, useChat } from '../chat/useChat';
import { feature } from './config';
import { sealBy } from '../chat/sealGate';

const MIME: Record<Format, string> = { pdf: 'application/pdf', png: 'image/png' };
type Got = { uri: string; size: number; drop: () => void };
async function take(id: string, format: Format, copy: 'own' | 'share'): Promise<Got> {
  const { apiUrl, token } = useSession.getState(); const headers = { authorization: `Bearer ${token}` }, bad = () => new Error($t('app.pay.no_file', 'The bill could not be opened. Try again.'));
  if (Platform.OS === 'web') { const r = await fetch(apiUrl + billPath(id, format, copy), { headers }); if (!r.ok) throw bad(); const b = await r.blob(), uri = URL.createObjectURL(b); return { uri, size: b.size, drop: () => URL.revokeObjectURL(uri) }; }
  const F: any = await import('expo-file-system/legacy'); const to = `${F.cacheDirectory}${Date.now()}-${billName(id, format)}`; const r = await F.downloadAsync(apiUrl + billPath(id, format, copy), to, { headers });
  const drop = () => { F.deleteAsync(to, { idempotent: true }).catch(() => {}); }; if (r.status !== 200) { drop(); throw bad(); }
  return { uri: r.uri, size: (await F.getInfoAsync(r.uri)).size ?? 0, drop };
}
/** PDF: the app's files, and it opens. Photo: the gallery. A browser downloads both. */
export async function saveBill(id: string, format: Format): Promise<string> {
  if (format === 'pdf' || Platform.OS === 'web') return downloadFile(billPath(id, format, 'own'), billName(id, format));
  const f = await take(id, 'png', 'own'); try { await toGallery(f.uri); } finally { f.drop(); } return $t('app.pay.in_gallery', 'Saved to your photos');
}
/** iPhone and browsers have a share sheet for files. Android has none without another package: there the bill opens in the phone's own viewer, which can share it. */
export const sharesFiles = (): boolean => Platform.OS === 'ios' || (Platform.OS === 'web' && typeof navigator !== 'undefined' && typeof (navigator as any).canShare === 'function');
export async function shareBill(id: string, format: Format): Promise<void> {
  const f = await take(id, format, 'share');
  if (Platform.OS === 'web') { try { const files = [new File([await (await fetch(f.uri)).blob()], billName(id, format), { type: MIME[format] })]; if (!(navigator as any).canShare({ files })) throw new Error($t('app.pay.no_share', 'This browser can’t share files. Save it instead.')); await (navigator as any).share({ files }).catch((e: any) => { if (e?.name !== 'AbortError') throw e; }); } finally { f.drop(); } return; }
  if (Platform.OS === 'ios') { try { await Share.share({ url: f.uri }); } finally { f.drop(); } return; }
  const F: any = await import('expo-file-system/legacy');      // Android: the viewer still reads the file after this returns, so the phone clears it from the cache later
  await (require('expo-intent-launcher') as typeof import('expo-intent-launcher')).startActivityAsync('android.intent.action.VIEW', { data: await F.getContentUriAsync(f.uri), flags: 1, type: MIME[format] });
}
/** Into a chat the person picked, after they saw what stands on it. An encrypted chat gets the photo encrypted on this phone; what can't go encrypted is asked about or stopped by the chat. The server isn't told that this was a bill. */
export async function sendBill(convId: string, id: string, format: Format, note: string): Promise<void> {
  const c = useChat.getState().convs.find(x => x.id === convId); if (!c) throw new Error($t('app.pay.not_sent', 'Not sent. Try again.'));
  const f = await take(id, format, 'share'), file = { uri: f.uri, name: `bill.${format}`, mime: MIME[format], size: f.size }, text = note.trim();
  if (billWay(sealBy(c), format, feature('e2eeMedia')) === 'sealed') { try { await chat.sendEncryptedMedia(convId, c.members[0].id, text, [{ ...file, kind: 'image' }]); } finally { f.drop(); } return; }
  try { await chat.send(convId, { text, kind: 'file' }, file); } catch (e) { f.drop(); throw e; }      // sent: the outbox still reads the file while it uploads
}
