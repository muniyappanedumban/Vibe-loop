// Which chat/Town files open in the app's own viewer (owner order, 7 Dec): any picture or video, by its name or its type.
// Everything else (pdf, zip, office files...) keeps the "Open file?" flow and its warnings. Pure: no React, no network.
const VIDEO = /\.(mp4|m4v|mov|webm|3gp|mkv)$/i;
const IMAGE = /\.(jpe?g|png|gif|webp|heic|heif|bmp)$/i;

/** 'video' or 'image' when the file is a picture or video, else null. A known type wins over the name. */
export function mediaKindOf(name?: string | null, mime?: string | null): 'video' | 'image' | null {
  const m = (mime ?? '').toLowerCase();
  if (m.startsWith('video/')) return 'video';
  if (m.startsWith('image/')) return 'image';
  if (m) return null;                       // a known non-media type (application/pdf…) is final
  const n = name ?? '';
  if (VIDEO.test(n)) return 'video';
  if (IMAGE.test(n)) return 'image';
  return null;
}
