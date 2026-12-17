// One PDF download for the app (LifeReel, chat export R21): signed-in fetch of a server PDF; web saves it, phones save to
// the app's files and open it. Throws the server's status so the caller can show it.
import { Linking, Platform } from 'react-native';
import { usePrivateUnlock, useSession } from './api';

export const downloadPdf = (path: string, name: string) => downloadFile(path, `${name}.pdf`);
/** Any file the server makes for this person (a report as PDF, Excel or CSV). `file`: its name with the ending. */
export async function downloadFile(path: string, file: string) {
  const { apiUrl, token } = useSession.getState(); const pu = usePrivateUnlock.getState();
  const headers = { authorization: `Bearer ${token}`, ...(pu.token && pu.until > Date.now() ? { 'x-private-unlock': pu.token } : {}) };   // a chat locked with the PIN asks for it, as call() does
  if (Platform.OS === 'web') {
    const r = await fetch(apiUrl + path, { headers }); if (!r.ok) throw new Error(/\.pdf$/.test(file) ? `PDF failed (${r.status})` : `The file could not be made (${r.status})`);
    const url = URL.createObjectURL(await r.blob()); const a = document.createElement('a'); a.href = url; a.download = file; a.click(); setTimeout(() => URL.revokeObjectURL(url), 4000); return 'Downloaded';
  }
  const { File, Directory, Paths } = require('expo-file-system');
  const f = await File.downloadFileAsync(apiUrl + path, new Directory(Paths.document), { headers });
  await Linking.openURL(f.uri).catch(() => {});
  return 'Saved to the app’s files';
}
