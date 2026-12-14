/** What the app may SAY about encryption. Words only: what is sent, and how, is decided elsewhere and not changed by this.
 *  A chat is only told "sealed when it can be" (some sends go out plain: stickers, quick replies, edits), and that when the feature is on, it is a 1:1, the server says both people have keys, and this device holds its own key. */
export type Said = { on: boolean; group: boolean; server: boolean; key: string | null };
export const reallySealed = (s: Said) => s.on === true && s.group === false && s.server === true && !!s.key;
export const chatWords = (s: Said) => (reallySealed(s)
  ? 'Messages here are end-to-end encrypted when both phones can do it. Those ones say END-TO-END above them.'
  : s.on && !s.group && s.server && !s.key ? 'This device has no encryption key, so this chat isn’t end-to-end encrypted here.' : 'This chat isn’t end-to-end encrypted.');
/** The lock on a message: it came sealed AND this device really opened it. */
export const CANT_OPEN = 'Can’t decrypt on this device';
export const hasLock = (enc: unknown, plain: string | null | undefined) => !!enc && typeof plain === 'string' && !plain.endsWith(CANT_OPEN);   // messages saved earlier have a lock sign in front
export const deviceWords = (on: boolean, key: string | null) => (!on
  ? { title: 'End-to-end encryption: off', body: 'Messages aren’t end-to-end encrypted. They’re protected on the way (HTTPS) and stored on LoopVib’s server.' }
  : !key
    ? { title: 'End-to-end encryption: not on this device', body: 'This device has no encryption key, so messages here aren’t end-to-end encrypted. They’re protected on the way (HTTPS) and stored on LoopVib’s server.' }
    : { title: 'End-to-end encryption: some 1:1 text only', body: 'This device has a key. 1:1 text can be end-to-end encrypted when all phones and browsers you are both signed in on have one; END-TO-END above a message shows that it was. A new phone, or the app installed again, can’t open messages that were encrypted before. Groups, media and calls aren’t, there’s no forward secrecy, and no outside expert has reviewed it.' });
