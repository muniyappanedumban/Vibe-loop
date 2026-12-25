// The name of a file as a person can use it. A phone calls a picture "98641.mp4" or "c7328a1c-ab54-….jpeg", and an old message only "file":
// that tells nobody which one it is, so the page says its kind and day instead (Storage & data, 26 Dec).
const BARE = /^(image|photo|picture|video|voice|audio|file|document|media|blob)$/i;
const NUMBERS = /^[\d_.\-\s]+\.[a-z0-9]{2,5}$/i;
const CODE = /^[0-9a-f]{8}-?[0-9a-f-]{8,}(\.[a-z0-9]{2,5})?$/i;
export const saysNothing = (name?: string | null): boolean => { const n = (name ?? '').trim(); return !n || BARE.test(n) || NUMBERS.test(n) || CODE.test(n); };

export type FileKind = 'photo' | 'video' | 'voice' | 'file';
/** What it is: by the kind the message had, else by the end of its name. */
export const fileKind = (kind?: string | null, name?: string | null): FileKind => {
  const k = (kind ?? '').toLowerCase(), end = (/\.([a-z0-9]{2,5})$/i.exec(name ?? '')?.[1] ?? '').toLowerCase();
  if (/image|photo|picture|gif/.test(k) || (!k && /^(jpe?g|png|webp|heic|gif)$/.test(end))) return 'photo';
  if (/video|round/.test(k) || (!k && /^(mp4|mov|webm|mkv|3gp)$/.test(end))) return 'video';
  if (/voice|audio/.test(k) || (!k && /^(m4a|mp3|ogg|wav|aac|opus)$/.test(end))) return 'voice';
  return 'file';
};
