// A picked photo made ready to send (Android). expo-image-picker opens the whole picture in memory when it makes it smaller: a 200 MP phone photo
// is about 800 MB, and the app hung or was closed (14 Dec: 12800 x 9600 in Hush, nothing for 24 s). So on Android the picker only copies the file and
// our own small part (modules/vl-photo) reads it at the size we send. A build without that part works as before.
export const MAX_SIDE = 4096;      // a 12 MP photo (4032 x 3024) keeps its full size
type Asset = { uri: string; type?: string | null; mimeType?: string | null; fileSize?: number | null; fileName?: string | null; width: number; height: number };
export type Shrinker = { shrink: (path: string, maxSide: number, quality: number) => Promise<{ path: string; width: number; height: number; size: number; mime: string }> };

export const wants = (a: Asset): boolean => a.type !== 'video' && !(a.mimeType ?? '').startsWith('video/') && (a.mimeType ?? '') !== 'image/gif' && a.uri.startsWith('file:');
/** One after another, so ten big photos are never open together. */
export async function smaller<T extends Asset>(list: T[], s: Shrinker, quality: number, say: string, drop: (uri: string) => void = () => {}): Promise<T[]> {
  const out: T[] = [];
  for (const a of list) {
    if (!wants(a)) { out.push(a); continue; }
    let r; try { r = await s.shrink(decodeURIComponent(a.uri.replace(/^file:\/\//, '')), MAX_SIDE, quality); } catch { throw new Error(say); }
    drop(a.uri);
    const base = (a.fileName ?? '').replace(/\.[^.]*$/, '') || 'photo';
    out.push({ ...a, uri: 'file://' + encodeURI(r.path), width: r.width, height: r.height, fileSize: r.size, mimeType: r.mime, fileName: `${base}.${r.mime === 'image/png' ? 'png' : 'jpg'}` });
  }
  return out;
}
