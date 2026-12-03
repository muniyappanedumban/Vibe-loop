// What may leave a sealed chat, and how. Pure: no key, no network. There is NO way back to plain text: what can't be sealed is refused, or is one of the kinds
// that aren't sealed today and is sent only after the person was told so for that very message.
export type Out = 'text' | 'quick' | 'id' | 'mystery' | 'timer' | 'place' | 'sticker' | 'forward' | 'contact' | 'caption' | 'scheduled' | 'decision' | 'poll' | 'photo' | 'video' | 'voice' | 'file' | 'viewonce' | 'zap' | 'gif' | 'share';
/** Words: they go through sendSealed, all of them. */
export const WORDS: ReadonlySet<Out> = new Set<Out>(['text', 'quick', 'id', 'mystery', 'timer', 'place', 'sticker', 'forward', 'contact']);
/** Not sealed today. A caption travels with its file, so it isn't either. */
export const OPEN: ReadonlySet<Out> = new Set<Out>(['caption', 'decision', 'poll', 'photo', 'video', 'voice', 'file', 'viewonce', 'zap', 'gif', 'share']);
/** sealed, group: as the loaded chat says. was: this phone remembers it as sealed (sealMemory.ts). Only an explicit true or false counts; anything else is "not known". */
export type Chat = { sealed: unknown; group: unknown; was: unknown };
export type Keys = 'ready' | 'none' | 'changed' | 'theirs missing' | 'unknown';
export type Way = { how: 'plain' } | { how: 'seal' } | { how: 'ask'; words: string } | { how: 'refuse'; words: string };
export const CHAT_UNKNOWN = 'Whether this chat is encrypted couldn’t be checked. Nothing was sent. Please try again.';
const WHY: Record<Exclude<Keys, 'ready'>, string> = {
  none: 'This phone has no key yet, so nothing can be sent encrypted. Nothing was sent.',
  changed: 'Their security code changed. Look at it before you send. Nothing was sent.',
  'theirs missing': 'They have no key yet, so nothing can be sent encrypted. Nothing was sent.',
  unknown: 'The keys couldn’t be checked. Nothing was sent. Please try again.',
};
const STOPPED = 'This chat was encrypted and now isn’t. It happens when one of you signs in with an older app. If you didn’t change that, don’t send anything private. Go on without encryption?';
/** told: the person was told, for this message, that it isn't encrypted, and goes on. opened: they were told that this chat stopped being encrypted, and go on (their answer ends the memory, not the server's). */
export function wayOut(kind: Out, c: Chat, keys: Keys, told = false, opened = false): Way {
  if (typeof c?.sealed !== 'boolean' || typeof c.group !== 'boolean' || typeof c.was !== 'boolean') return { how: 'refuse', words: CHAT_UNKNOWN };
  if (!c.sealed) return !c.was || opened === true ? { how: 'plain' } : { how: 'ask', words: STOPPED };
  if (c.group) return { how: 'refuse', words: 'Group chats can’t be encrypted yet. Nothing was sent.' };
  if (OPEN.has(kind)) return told === true ? { how: 'plain' } : { how: 'ask', words: 'This isn’t encrypted. VibeLoop’s servers can read it. Send it anyway?' };
  if (kind === 'scheduled') return { how: 'refuse', words: 'A message for later can’t be encrypted yet. Nothing was saved.' };
  if (!WORDS.has(kind)) return { how: 'refuse', words: 'This can’t be sent encrypted. Nothing was sent.' };
  return keys === 'ready' ? { how: 'seal' } : { how: 'refuse', words: Object.hasOwn(WHY, keys) ? WHY[keys] : WHY.unknown };
}
/** The lock beside the composer: shown only where the next thing typed really is sealed. */
export const lockShown = (c: Chat, keys: Keys): boolean => wayOut('text', c, keys).how === 'seal';
export type Sealed = { v: number; nonce: string; boxes?: Record<string, string>; senderKey: string };
/** After sealing was tried: an error, a half message or one that a key of theirs can't open is never sent, and never turned into a plain one. theirs: the keys it was meant for. */
export function afterSeal(enc: Sealed | null | undefined, theirs: string[], keyChanged: boolean): { send: Sealed } | { refuse: string } {
  if (keyChanged !== false) return { refuse: WHY.changed };
  const b = enc?.boxes; const text = (x: unknown) => typeof x === 'string' && x.length > 0;
  const whole = !!enc && enc.v === 2 && text(enc.nonce) && text(enc.senderKey) && !!b && typeof b === 'object' && theirs.length > 0 && theirs.every(k => text(b[k]));
  return whole ? { send: { v: 2, nonce: enc!.nonce, boxes: b, senderKey: enc!.senderKey } } : { refuse: theirs.length ? WHY.unknown : WHY['theirs missing'] };
}
