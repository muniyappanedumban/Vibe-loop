// One way for every file the server makes for a person (a receipt, an invoice, a statement, a report): fetched with the person's own sign-in, then given to them.
// A browser downloads it. An iPhone shows its share sheet (Save to Files, Print, send). Android opens it in the phone's own viewer; where no app can open it, the person picks a folder.
import { Platform, Share } from 'react-native';
import { refreshAccess, usePrivateUnlock, useSession } from './api';
import { t as $t } from './config';
import { fileWords, mimeOf, safeName, saidBy } from './fileSay';

export type Got = { uri: string; size: number; drop: () => void };
export class FileError extends Error { constructor(public status: number, msg: string) { super(msg); } }

/** The file itself, on this phone or in this browser. A sign-in that has just ended is renewed once, as for every other call. */
export async function fetchFile(path: string, file: string): Promise<Got> {
  for (let again = false; ; again = true) {
    const { apiUrl, token } = useSession.getState(), pu = usePrivateUnlock.getState(); let status = 0, body = '';
    const headers = { authorization: `Bearer ${token}`, ...(pu.token && pu.until > Date.now() ? { 'x-private-unlock': pu.token } : {}) };   // a chat locked with the PIN asks for it, as call() does
    if (Platform.OS === 'web') {
      const r = await fetch(apiUrl + path, { headers }).catch(() => null);
      if (r?.ok) { const b = await r.blob(), uri = URL.createObjectURL(b); return { uri, size: b.size, drop: () => URL.revokeObjectURL(uri) }; }
      status = r?.status ?? 0; body = r ? await r.text().catch(() => '') : '';
    } else {
      const F: any = await import('expo-file-system/legacy'), dir = `${F.cacheDirectory}files-${Date.now()}/`, to = dir + safeName(file);      // a folder of its own: the same file can be taken twice
      const drop = () => { F.deleteAsync(dir, { idempotent: true }).catch(() => {}); };
      await F.makeDirectoryAsync(dir, { intermediates: true }).catch(() => {});
      const r = await F.downloadAsync(apiUrl + path, to, { headers }).catch(() => null);
      if (r?.status === 200) return { uri: r.uri, size: (await F.getInfoAsync(r.uri)).size ?? 0, drop };
      status = r?.status ?? 0; body = r ? await F.readAsStringAsync(to).catch(() => '') : ''; drop();
    }
    if (status === 401 && !again && await refreshAccess()) continue;
    throw new FileError(status, fileWords(status, saidBy(body), $t));
  }
}

/** Android: the phone's own app for this kind of file. The app reads it after this returns, so the copy stays in the cache, which the phone clears. false = no app can open it. */
export async function openInApp(uri: string, mime: string): Promise<boolean> {
  const F: any = await import('expo-file-system/legacy'), I = require('expo-intent-launcher') as typeof import('expo-intent-launcher');
  try { await I.startActivityAsync('android.intent.action.VIEW', { data: await F.getContentUriAsync(uri), flags: 1, type: mime }); return true; } catch { return false; }
}
/** Android, for a file no app opens: a real copy in a folder the person picks. false = they closed the list of folders. */
async function keepInFolder(uri: string, file: string, mime: string): Promise<boolean> {
  const { Directory, File } = require('expo-file-system'); let dir: any; try { dir = await Directory.pickDirectoryAsync(); } catch { return false; }
  const src = new File(uri); dir.createFile(safeName(file), mime).write(await src.bytes()); return true;
}

export const downloadPdf = (path: string, name: string) => downloadFile(path, `${name}.pdf`);
/** Any file the server makes for this person. `file`: its name with the ending. Says what happened; throws FileError in plain words. */
export async function downloadFile(path: string, file: string): Promise<string> {
  const f = await fetchFile(path, file), mime = mimeOf(file), saved = () => $t('app.file.saved', 'Saved'), not = () => $t('app.file.not_saved', 'Not saved');
  if (Platform.OS === 'web') { const a = document.createElement('a'); a.href = f.uri; a.download = safeName(file); a.click(); setTimeout(f.drop, 4000); return $t('app.file.downloaded', 'Downloaded'); }
  if (Platform.OS === 'ios') { try { return (await Share.share({ url: f.uri })).action === Share.dismissedAction ? not() : $t('app.file.done', 'Done'); } finally { f.drop(); } }
  if (await openInApp(f.uri, mime)) return $t('app.file.opened', 'Opened');
  try { return (await keepInFolder(f.uri, file, mime)) ? saved() : not(); } finally { f.drop(); }
}
