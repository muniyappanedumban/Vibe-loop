/** L1181 Friend Code (features.friendCode, OFF): the same alphabet and length as the server's friend_codes.py (commit 659819409). */
export const FRIEND_CODE_ALPHABET = '23456789ABCDEFGHJKMNPQRSTVWXYZ';
export const FRIEND_CODE_LENGTH = 8;
/** POST /me/friend-code answers {code, until}; there is no GET, so the app keeps it only while the card is open. */
export type FriendCode = { code: string; until: number };
/** What the person typed, as the server reads it: upper case, only the code's letters (spaces and dashes dropped). */
export const cleanFriendCode = (s: string) => s.toUpperCase().split('').filter(c => FRIEND_CODE_ALPHABET.includes(c)).join('').slice(0, FRIEND_CODE_LENGTH);
export const friendCodeReady = (s: string) => cleanFriendCode(s).length === FRIEND_CODE_LENGTH;
/** Shown in two halves, easier to read out: ABCD-EFGH. */
export const showFriendCode = (c: string) => c.length === FRIEND_CODE_LENGTH ? `${c.slice(0, 4)}-${c.slice(4)}` : c;
/** Still worth showing: made and not yet past its time (it may already be used; the server answers the same then). */
export const friendCodeLive = (f: FriendCode | null | undefined, now = Date.now()) => !!f?.code && (f.until ?? 0) > now;
