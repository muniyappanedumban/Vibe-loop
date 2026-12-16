// Saves a PNG made on this device. Web: a download. iPhone: the share sheet, which has "Save Image". Android: a picture or
// video goes to the gallery; without that permission, and for a PDF or text, the person picks the folder.
import { Platform, Share } from 'react-native';

/** false = the person closed the sheet or the folder picker. */
export const savePng = (base64: string, name: string) => saveFile(base64, name, 'png', 'image/png');
/** The same for any file made here or sent by the server as base64 (a PDF of a design). */
export const saveFile = (base64: string, name: string, ext: string, mime: string): Promise<boolean> => put(base64.replace(/\s/g, ''), true, name, ext, mime);
/** A copy of somebody's words or data, whole, as a real file. Sent as text it was cut short, and a long one can't be shared at all on Android. */
export const saveText = (text: string, name: string, ext: 'json' | 'csv' | 'txt' | 'srt' | 'vtt'): Promise<boolean> => put(text, false, name, ext, { json: 'application/json', csv: 'text/csv', txt: 'text/plain', srt: 'application/x-subrip', vtt: 'text/vtt' }[ext]);
/** A chat's or person's name as part of a file name. */
export const asFileName = (t: string, other = 'chat') => (t.replace(/[^\p{L}\p{M}\p{N}]+/gu, '-').replace(/^-|-$/g, '') || other).slice(0, 40);
async function put(data: string, b64: boolean, name: string, ext: string, mime: string): Promise<boolean> {
  if (Platform.OS === 'web') {
    const a = document.createElement('a'); const url = b64 ? `data:${mime};base64,${data}` : URL.createObjectURL(new Blob([data], { type: mime }));
    a.href = url; a.download = `${name}.${ext}`; a.click(); if (!b64) setTimeout(() => URL.revokeObjectURL(url), 4000); return true;
  }
  const how = b64 ? { encoding: 'base64' } : undefined;
  const { File, Directory, Paths } = require('expo-file-system');
  if (Platform.OS === 'android') {
    if (/^(image|video)\//.test(mime)) {
      const g = new File(Paths.cache, `${name}-${Date.now()}.${ext}`);
      try { await g.write(data, how); await require('./gallery').toGallery(g.uri); return true; } catch { /* no access given, or an odd phone: a folder still works */ } finally { try { g.delete(); } catch { /* not written */ } }
    }
    let dir: any; try { dir = await Directory.pickDirectoryAsync(); } catch { return false; }
    await dir.createFile(`${name}.${ext}`, mime).write(data, how); return true;
  }
  const f = new File(Paths.cache, `${name}.${ext}`); if (f.exists) f.delete();
  await f.write(data, how);
  return (await Share.share({ url: f.uri })).action !== Share.dismissedAction;
}
