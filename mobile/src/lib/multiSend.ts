/** L1203/L1204/L1208: several files of mixed types in one Hush send (features.chatMultiSend, strict OFF), POST /conv/{cid}/messages/batch. Pure: test/multiSend.test.ts. */
export type MultiFile = { uri: string; name: string; mime: string; size: number };
export type BatchItem = { id: string; kind: 'file'; text: string; attachment: { url: string }; replyTo?: string; expireAfterSec?: number };
export type FileSort = 'photo' | 'video' | 'audio' | 'pdf' | 'document';

export const MULTI_DEFAULT_MAX = 10;

/** The admin's limits.chatMultiSendMax, kept within what the server accepts (2..50). */
export function multiMax(limit: number | undefined): number {
  const n = Math.floor(Number(limit));
  return Number.isFinite(n) && n >= 2 ? Math.min(n, 50) : MULTI_DEFAULT_MAX;
}

export function sortOf(mime: string): FileSort {
  const m = (mime || '').toLowerCase();
  if (m.startsWith('image/')) return 'photo';
  if (m.startsWith('video/')) return 'video';
  if (m.startsWith('audio/')) return 'audio';
  if (m === 'application/pdf') return 'pdf';
  return 'document';
}

/** Photo quality handed to the picker: 1 (no re-compression from us) only when "Original quality" is on. */
export function photoQuality(original: boolean, usual: number): number {
  return original ? 1 : usual;
}

/** One message per file, in the order picked; the caption and the reply go with the first. */
export function batchItems(urls: string[], ids: string[], o: { caption?: string; replyTo?: string; expireAfterSec?: number } = {}): BatchItem[] {
  return urls.map((url, i) => ({
    id: ids[i], kind: 'file' as const, text: i === 0 ? (o.caption ?? '').trim() : '', attachment: { url },
    ...(i === 0 && o.replyTo ? { replyTo: o.replyTo } : {}),
    ...(o.expireAfterSec ? { expireAfterSec: o.expireAfterSec } : {}),
  }));
}
