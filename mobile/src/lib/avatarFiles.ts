// What "My avatar" leaves on this phone, and how it goes again: the copies the photo picker makes of the person's own photos, and our own pictures of the avatar in the cache. (features.myAvatar, OFF)
import { onLeave } from './accountScope';
import { FILE, isPickedCopy } from './myAvatar';
type Fs = { cache: string; list: () => { name: string; uri: string }[]; drop: (uri: string) => void } | null;
/** The cache of this phone; null in the web app, where a picked photo is only an address in memory. */
function phone(): Fs {
  try { const { Platform } = require('react-native'); if (Platform.OS === 'web') return null; const { Directory, File, Paths } = require('expo-file-system');
    return { cache: Paths.cache.uri, list: () => new Directory(Paths.cache).list().filter((f: any) => f instanceof File), drop: uri => { const f = new File(uri); if (f.exists) f.delete(); } }; } catch { return null; }
}
const each = (l: string[], f: (u: string) => void) => { for (const u of l) try { f(u); } catch { /* gone already */ } };
/** Every copy the picker made for us is deleted: used, refused or broken. The photo in the gallery is never touched. */
export function forgetPicked(list: { uri: string; film?: string }[], fs: Fs = phone()): void {
  each(list.flatMap(x => (x.film ? [x.uri, x.film] : [x.uri])), u => { if (u.startsWith('blob:')) URL.revokeObjectURL(u); else if (fs && isPickedCopy(u, fs.cache)) fs.drop(u); });
}
/** Our own pictures of the avatar and the copy of its data. */
export function clearMine(fs: Fs = phone()): void {
  try { const l = (fs?.list() ?? []).filter(f => f.name.startsWith(FILE)).map(f => f.uri); if (!l.length) return; try { require('./showUrl').dropSent(l); } catch { /* nothing was sent */ } each(l, u => fs!.drop(u)); } catch { /* the phone clears its cache itself */ }
}
/** Sends one picture of the avatar and has the server mark that very file, so a post with it says that it was drawn. */
export async function sendMine(uri: string): Promise<string> {
  const { uploadMedia } = require('./uploads') as typeof import('./uploads'), { call } = require('./api') as typeof import('./api');
  const { url } = await uploadMedia(uri, 'image/png', `${FILE}.png`); await call('POST', '/me/avatar/picture', { url }); return url;
}
onLeave(() => clearMine());      // a shared phone: the next account finds none of them
