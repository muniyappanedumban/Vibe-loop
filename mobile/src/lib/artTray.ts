// A photo made on this phone (a beauty look, a photo filter, a collage) takes the place of the one in the tray, with its real size on the disk.
import type { PickedMedia } from './media';
type Tray = { replace: (id: string, f: PickedMedia) => boolean };
export async function madeFile(f: { uri: string; w: number; h: number }, name = `look-${Date.now()}.jpg`): Promise<PickedMedia> {
  let size = 0; try { const F: any = await import('expo-file-system/legacy'); size = (await F.getInfoAsync(f.uri))?.size ?? 0; } catch { /* a browser */ }
  return { uri: f.uri, name, mime: 'image/jpeg', size, kind: 'image', width: f.w, height: f.h };
}
export async function putArt(tray: Tray, id: string, f: { uri: string; w: number; h: number }, onError: (m: string) => void) { if (!tray.replace(id, await madeFile(f))) onError('Your media is being posted, so it was not changed'); }
