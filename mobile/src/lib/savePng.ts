// Saves a PNG made on this device. Web: a download. iPhone: the share sheet, which has "Save Image". Android: the person picks the folder.
import { Platform, Share } from 'react-native';

/** false = the person closed the sheet or the folder picker. */
export async function savePng(base64: string, name: string): Promise<boolean> {
  const data = base64.replace(/\s/g, '');
  if (Platform.OS === 'web') { const a = document.createElement('a'); a.href = `data:image/png;base64,${data}`; a.download = `${name}.png`; a.click(); return true; }
  const { File, Directory, Paths } = require('expo-file-system');
  if (Platform.OS === 'android') {
    let dir: any; try { dir = await Directory.pickDirectoryAsync(); } catch { return false; }
    await dir.createFile(`${name}.png`, 'image/png').write(data, { encoding: 'base64' }); return true;
  }
  const f = new File(Paths.cache, `${name}.png`); if (f.exists) f.delete();
  await f.write(data, { encoding: 'base64' });
  return (await Share.share({ url: f.uri })).action !== Share.dismissedAction;
}
