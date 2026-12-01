// Antakshari and Word Chain letter rule (R51): the next line or word must start with the last letter of the previous one.
// Antakshari in the app checks only the letter of what people TYPE; songs themselves are never hosted (original/licensed only).
export const lastLetter = (s: string) => { const m = s.normalize('NFC').trim().match(/[\p{L}][\p{M}]*(?=[^\p{L}]*$)/u); return m ? m[0].toLowerCase() : ''; };
export const firstLetter = (s: string) => { const m = s.normalize('NFC').trim().match(/^[^\p{L}]*([\p{L}][\p{M}]*)/u); return m ? m[1].toLowerCase() : ''; };
export const chains = (prev: string, next: string) => !!next.trim() && (!prev || firstLetter(next) === lastLetter(prev));
/** Word Chain (solo, on the phone): our own everyday words, a few per letter, so there is always something to tap. */
export const CHAIN_WORDS: readonly string[] = ('apple anchor arrow banana basket bridge candle carrot cloud dance desert dragon eagle earth engine forest feather flower garden giraffe guitar honey hammer harbor island igloo ink jungle jacket jelly kite kettle koala lemon ladder lantern mango market mirror night needle nest orange ocean owl pepper pillow planet queen quilt quiet river rocket rainbow sugar sunset spider tiger tomato tunnel umbrella uncle unicorn violin valley velvet window wallet walnut xylophone yellow yogurt yacht zebra zipper zoo').split(' ');
/** Up to n words that may follow `prev`, not already used, in list order. */
export const wordsFor = (prev: string, used: readonly string[], n = 3) => CHAIN_WORDS.filter(w => chains(prev, w) && !used.includes(w)).slice(0, n);
