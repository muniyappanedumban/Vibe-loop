// Saves a PNG made on this device. Web: a download. iPhone: the share sheet, which has "Save Image". Android: the person picks the folder.
import { Platform, Share } from 'react-native';

/** false = the person closed the sheet or the folder picker. */
export const savePng = (base64: string, name: string) => saveFile(base64, name, 'png', 'image/png');
/** The same for any file made here or sent by the server as base64 (a PDF of a design). */
export async function saveFile(base64: string, name: string, ext: string, mime: string): Promise<boolean> {
  const data = base64.replace(/\s/g, '');
  if (Platform.OS === 'web') { const a = document.createElement('a'); a.href = `data:${mime};base64,${data}`; a.download = `${name}.${ext}`; a.click(); return true; }
  const { File, Directory, Paths } = require('expo-file-system');
  if (Platform.OS === 'android') {
    let dir: any; try { dir = await Directory.pickDirectoryAsync(); } catch { return false; }
    await dir.createFile(`${name}.${ext}`, mime).write(data, { encoding: 'base64' }); return true;
  }
  const f = new File(Paths.cache, `${name}.${ext}`); if (f.exists) f.delete();
  await f.write(data, { encoding: 'base64' });
  return (await Share.share({ url: f.uri })).action !== Share.dismissedAction;
}
