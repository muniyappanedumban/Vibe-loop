import type { PickedMedia } from './media';
/** Tap order is the post order; a second tap takes it out; never more than max. */
export function toggleOrder(sel: string[], id: string, max: number): string[] {
  if (sel.includes(id)) return sel.filter(x => x !== id);
  return sel.length >= max ? sel : [...sel, id];
}
export function pickedFromAsset(a: { uri: string; filename?: string; mediaType: string; duration?: number; width?: number; height?: number }): PickedMedia {
  const video = a.mediaType === 'video'; const name = a.filename || a.uri.split('/').pop() || (video ? 'video.mp4' : 'photo.jpg');
  return { uri: a.uri, name, kind: video ? 'video' : 'image', mime: video ? 'video/mp4' : 'image/jpeg', durationSec: video ? a.duration : undefined, width: a.width, height: a.height } as PickedMedia;
}
