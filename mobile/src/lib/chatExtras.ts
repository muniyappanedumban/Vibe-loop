/** Plain rules for the 15 Dec additions (test/chatExtras.test.ts). */
/** The list with one item picked up and put in another's place. */
export function movedTo<T extends { id: string }>(list: T[], from: string, to: string): T[] {
  const a = list.findIndex(x => x.id === from), b = list.findIndex(x => x.id === to); if (a < 0 || b < 0 || a === b) return list;
  const out = list.slice(); const [x] = out.splice(a, 1); out.splice(b, 0, x); return out;
}
export const PART = 380_000, MAX_PARTS = 60;
/** A locked file cut into pieces the server takes. null: too big to move this way. */
export function parts(text: string, size = PART, most = MAX_PARTS): string[] | null {
  const n = Math.ceil(text.length / size); if (!n || n > most) return null;
  return Array.from({ length: n }, (_, i) => text.slice(i * size, (i + 1) * size));
}
const LETTERS = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789';   // 31: nothing that looks like another
/** 16 letters in fours (79 bits). bytes: from the phone's secure random source; 248 and up are skipped so every letter is as likely. */
export function newCode(random: (n: number) => Uint8Array): string {
  let s = ''; while (s.length < 16) for (const b of random(32)) if (b < 248 && s.length < 16) s += LETTERS[b % 31];
  return s.match(/.{4}/g)!.join('-');
}
/** What a person typed or scanned, as the code: capitals, no spaces; '' when it is not one. */
export function readCode(t: string): string {
  const s = t.toUpperCase().replace(/[^A-Z0-9]/g, ''); return s.length === 16 && [...s].every(c => LETTERS.includes(c)) ? s.match(/.{4}/g)!.join('-') : '';
}
/** yyyy-mm-dd for the server, and whether a day is still to come. month: 0-11. */
export const dayKey = (y: number, m: number, d: number) => `${y}-${String(m + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
export const isFuture = (y: number, m: number, d: number, now = new Date()) => new Date(y, m, d).getTime() > now.getTime();
/** Where one list of Videos comes from. Friends has its own route (features.videosFriends). */
export const flicksPath = (mode: string, cursor?: string | null) => (mode === 'friends' ? `/feed/friends-videos${cursor ? `?cursor=${encodeURIComponent(cursor)}` : ''}` : `/feed/v2?mode=${mode}&kind=video${cursor ? `&cursor=${encodeURIComponent(cursor)}` : ''}`);
