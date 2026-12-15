// Save to the phone's gallery (owner OK 12 Dec: expo-media-library, under admin control).
// saveUrlToGallery: features.mediaDownloads; the file comes from the server's signed download link (the author's setting is asked there).
// autoSaveOwn: features.autoSaveOwnPosts AND the person's own setting (settings.autoSaveOwn), both OFF; saves the file already on this phone.
// The phone asks for add-only photo access the first time; web keeps the browser download.
import { Platform, Linking } from 'react-native';
import { useConfig } from './config';

const on = (k: string) => (useConfig.getState().cfg.features as any)?.[k] === true;
async function lib() {
  // @ts-ignore: owner-approved package (12 Dec); types come with npm ci
  const M: any = await import('expo-media-library/legacy');      // in version 58 the plain import throws on every save
  let p = await M.getPermissionsAsync(true); if (p.status !== 'granted') p = await M.requestPermissionsAsync(true);      // write only: we add to the gallery, we never read it
  if (p.status !== 'granted') throw new Error('Photo access was not given');
  return M;
}
export async function saveUrlToGallery(url: string, name: string): Promise<'gallery' | 'browser'> {
  if (Platform.OS === 'web' || !on('mediaDownloads')) { await Linking.openURL(url); return 'browser'; }
  const F: any = await import('expo-file-system/legacy');
  const end = /\.\w{2,5}$/.test(name) ? '' : url.split('?')[0].match(/\.\w{2,5}$/)?.[0] ?? '';      // the phone tells a photo from a video by the ending; without one it refuses the file
  const to = F.cacheDirectory + `save-${Date.now()}-${name.replace(/[^\w.-]/g, '_')}${end}`;
  const out = await F.downloadAsync(url, to);
  if (!out || (out.status && out.status >= 400)) throw new Error('The download didn\'t finish');
  try { const M = await lib(); await M.saveToLibraryAsync(out.uri).catch(() => { throw new Error('The photo or video could not be saved. Try again.'); }); } finally { F.deleteAsync(out.uri, { idempotent: true }).catch(() => {}); }
  return 'gallery';
}
/** A picture or video made on this phone by the person's own tap on Save. */
export const toGallery = async (localUri: string) => { await (await lib()).saveToLibraryAsync(localUri); };
export const autoSaveWanted = () => Platform.OS !== 'web' && on('autoSaveOwnPosts') && ((require('../store/useStore').useStore.getState().settings ?? {}) as any).autoSaveOwn === true;
/** After one's own post is published: copy the photo/video that is already on this phone into the gallery. Never blocks or fails the post. */
export async function autoSaveOwn(localUri?: string | null) {
  if (!localUri || !autoSaveWanted()) return;
  try { await (await lib()).saveToLibraryAsync(localUri); } catch { /* the post is out; a gallery copy is a bonus */ }
}
