// R138 (owner confirmed, R139): the 5-character VibeLoop ID. The server gives it; the app only reads, shows and searches it.
export const SID_ALPHABET = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789';   // no 0 O 1 I L
/** What a person typed, made comparable: capitals, no spaces or dashes. */
export const normSid = (s: string) => String(s ?? '').toUpperCase().replace(/[\s-]/g, '');
export const isShortId = (s: string) => { const v = normSid(s); return /^[A-HJKMNP-Z2-9]{5}$/.test(v) && /[A-Z]/.test(v) && /[2-9]/.test(v); };
/** For screen readers: "K 7 Q 2 M", letter by letter. */
export const spokenSid = (s: string) => normSid(s).split('').join(' ');
