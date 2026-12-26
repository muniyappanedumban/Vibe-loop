// UX gap 38 (owner, 26 Dec): one place that picks "photo" or "photos", next to lib/locale.ts (num). Kept in its own file while
// another lane changes locale.ts; it can move into locale.ts later. A phone whose engine has no Intl.PluralRules uses the English
// rule it would give (one = exactly 1), so nothing breaks there.
import { LOCALE, num } from './locale';

const PLURAL = typeof Intl !== 'undefined' && typeof (Intl as any).PluralRules === 'function' ? new Intl.PluralRules(LOCALE) : null;
/** The word for n: plural(1, 'photo', 'photos') = 'photo', plural(3, …) = 'photos'. Pass words that went through $t. */
export const plural = (n: number, one: string, other: string) => ((PLURAL ? PLURAL.select(n) : Math.abs(n) === 1 ? 'one' : 'other') === 'one' ? one : other);
/** A whole number and its word: "1 photo", "3 photos", "1,20,000 photos" (Indian grouping). */
export const count = (n: number, one: string, other: string) => `${num(n)} ${plural(n, one, other)}`;
/** A whole sentence with its number in it, so each language can put the number where it belongs:
 *  many(n, $t('…_1', '{n} replay left'), $t('…', '{n} replays left')). */
export const many = (n: number, one: string, other: string) => plural(n, one, other).replace('{n}', num(n));
