// One PDF download for the app (LifeReel, chat export R21): signed-in fetch of a server PDF; web saves it, phones save to
// the app's files and open it. Throws the server's status so the caller can show it.
import { Linking, Platform } from 'react-native';
import { useSession } from './api';

export async function downloadPdf(path: string, name: string) {
  const { apiUrl, token } = useSession.getState();
  if (Platform.OS === 'web') {
    const r = await fetch(apiUrl + path, { headers: { authorization: `Bearer ${token}` } }); if (!r.ok) throw new Error(`PDF failed (${r.status})`);
    const url = URL.createObjectURL(await r.blob()); const a = document.createElement('a'); a.href = url; a.download = `${name}.pdf`; a.click(); setTimeout(() => URL.revokeObjectURL(url), 4000); return 'Downloaded';
  }
  const { File, Directory, Paths } = require('expo-file-system');
  const f = await File.downloadFileAsync(apiUrl + path, new Directory(Paths.document), { headers: { authorization: `Bearer ${token}` } });
  await Linking.openURL(f.uri).catch(() => {});
  return 'Saved to the app’s files';
}
