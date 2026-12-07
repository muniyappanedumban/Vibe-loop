/** A creative's first picture: the signed link the server gives its owner (a file not yet public opens only with it, the real-user check
 *  found it broken), else the plain one. Pure: test/firstPicture.test.ts. */
export const firstPicture = (m?: { url?: string; view?: string }[]): string | undefined => m?.[0]?.view || m?.[0]?.url;
