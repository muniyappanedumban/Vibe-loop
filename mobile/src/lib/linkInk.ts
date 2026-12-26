// 26 Dec: small words in the brand blue were 3.7 to 4.2 to 1 on the page and on soft blue boxes; WCAG AA asks for 4.5. Small links take this colour; icons, large titles and buttons keep the brand blue.
import { C } from '../theme/tokens';
import { readOn } from './contrast';
/** The brand colour for small words, measured on the soft box, the harder of the two grounds. Asked while drawing, so it follows the theme. */
export const linkInk = (): string => readOn(C.violet, C.violetSoft);
