// Antakshari and Word Chain letter rule (R51): the next line or word must start with the last letter of the previous one.
// Antakshari in the app checks only the letter of what people TYPE; songs themselves are never hosted (original/licensed only).
export const lastLetter = (s: string) => { const m = s.normalize('NFC').trim().match(/[\p{L}][\p{M}]*(?=[^\p{L}]*$)/u); return m ? m[0].toLowerCase() : ''; };
export const firstLetter = (s: string) => { const m = s.normalize('NFC').trim().match(/^[^\p{L}]*([\p{L}][\p{M}]*)/u); return m ? m[1].toLowerCase() : ''; };
export const chains = (prev: string, next: string) => !!next.trim() && (!prev || firstLetter(next) === lastLetter(prev));
