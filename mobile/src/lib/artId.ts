import { useId } from 'react';
/** A name for a gradient or a cut-out that only this drawing has. In a browser all pages share one list of names, and the first one counts: a page
 *  that is hidden under this one kept the name, so the colour of the page on top was missing (the cart's title stood white on white, 27 Dec). */
export const useArtId = (name: string) => name + useId().replace(/\W/g, '');
