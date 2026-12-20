// M09: a picked video made smaller on the phone before it is sent (Android). iPhone already does it in the picker (videoExportPreset).
// Our own small part (modules/vl-video, androidx media3) does the work; a build without it, or features.videoShrink OFF, sends the video as picked.
export const MAX_HEIGHT = 1280;            // 720p-class long side kept at most 1280
export const MIN_BYTES = 8 * 1048576;      // small videos are sent untouched
type Asset = { uri: string; type?: string | null; mimeType?: string | null; fileSize?: number | null; fileName?: string | null; width: number; height: number };
export type VideoShrinker = { shrink: (path: string, maxSide: number) => Promise<{ path: string; width: number; height: number; size: number }> };

export const wantsVideo = (a: Asset): boolean => (a.type === 'video' || (a.mimeType ?? '').startsWith('video/')) && a.uri.startsWith('file:')
  && ((a.fileSize ?? 0) >= MIN_BYTES || Math.max(a.width, a.height) > MAX_HEIGHT);
/** One after another. A failure, or a result that is not smaller, keeps the picked video: shrinking is a saving, never a reason to refuse. */
export async function smallerVideos<T extends Asset>(list: T[], s: VideoShrinker, drop: (uri: string) => void = () => {}): Promise<T[]> {
  const out: T[] = [];
  for (const a of list) {
    if (!wantsVideo(a)) { out.push(a); continue; }
    let r; try { r = await s.shrink(decodeURIComponent(a.uri.replace(/^file:\/\//, '')), MAX_HEIGHT); } catch { out.push(a); continue; }
    if (!r || !(r.size > 0) || (a.fileSize && r.size >= a.fileSize)) { if (r?.path) drop('file://' + encodeURI(r.path)); out.push(a); continue; }
    const base = (a.fileName ?? '').replace(/\.[^.]*$/, '') || 'video';
    out.push({ ...a, uri: 'file://' + encodeURI(r.path), width: r.width, height: r.height, fileSize: r.size, mimeType: 'video/mp4', fileName: `${base}.mp4` });
  }
  return out;
}
