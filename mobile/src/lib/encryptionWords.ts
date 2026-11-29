/** What the app may SAY about encryption. Words only: what is sent, and how, is decided elsewhere and not changed by this.
 *  "Encrypted" is said for a chat only when the feature is on, it is a 1:1, the server says both people have keys, and this device holds its own key. */
export type Said = { on: boolean; group: boolean; server: boolean; key: string | null };
export const reallySealed = (s: Said) => s.on === true && s.group === false && s.server === true && !!s.key;
export const chatWords = (s: Said) => (reallySealed(s)
  ? 'Text here is end-to-end encrypted. Photos, voice notes, polls, view-once and calls aren’t.'
  : s.on && !s.group && s.server && !s.key ? 'This device has no encryption key, so this chat isn’t end-to-end encrypted here.' : 'This chat isn’t end-to-end encrypted.');
export const composerWord = (s: Said) => (reallySealed(s) ? 'Encrypted message' : 'Message');
export const deviceWords = (on: boolean, key: string | null) => (!on
  ? { title: 'End-to-end encryption: off', body: 'Messages aren’t end-to-end encrypted. They’re protected on the way (HTTPS) and stored on VibeLoop’s server.' }
  : !key
    ? { title: 'End-to-end encryption: not on this device', body: 'This device has no encryption key, so messages here aren’t end-to-end encrypted. They’re protected on the way (HTTPS) and stored on VibeLoop’s server.' }
    : { title: 'End-to-end encryption: some 1:1 text only', body: 'This device has a key. 1:1 text is end-to-end encrypted only when the other person has one too; each chat says whether it is. Groups, media and calls aren’t, there’s no forward secrecy, and no outside expert has reviewed it.' });
