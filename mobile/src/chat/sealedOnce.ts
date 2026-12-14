// Sealed view-once (features.sealedViewOnce, OFF): the pure rules, tested in test/sealedOnce.test.ts.
// In an end-to-end encrypted 1:1 chat a view-once message is sealed like any other, marked viewOnce for the server.
// The receiver's phone shows it once, sends the "opened" ack (the server then deletes the ciphertext and its encrypted files),
// and keeps only the tombstone. It can't be copied, forwarded or saved.
import { CANT_OPEN } from '../lib/encryptionWords';

export type OnceChoice = 'plain' | 'sealed' | 'hidden';
/** plain: the ordinary (not encrypted) view-once. sealed: sealed view-once. hidden: no view-once button here, and a line says why. */
export function viewOnceChoice(o: { sealed: boolean; group: boolean; on: boolean }): OnceChoice {
  if (!o.sealed) return 'plain';
  return o.on && !o.group ? 'sealed' : 'hidden';
}
type M = { id: string; kind?: string; sealedOnce?: boolean; plain?: string; media?: unknown[]; enc?: unknown; opened?: boolean; from?: string };
export const isSealedOnce = (m: M): boolean => m.kind === 'viewonce' && m.sealedOnce === true;
/** Something this phone can show: words it opened, or encrypted files. Never the "can't open" line. */
export const canShowOnce = (m: M): boolean => isSealedOnce(m) && m.from !== 'me' && !m.opened && ((!!m.plain && m.plain !== CANT_OPEN) || !!m.media?.length);
/** After the ack: this phone keeps only the tombstone. */
export function dropOnce<T extends M>(ms: T[], id: string): T[] {
  return ms.map(m => (m.id === id ? { ...m, plain: undefined, media: undefined, enc: null, opened: true } : m));
}
/** Copy and Forward are never offered for a view-once message. */
export const mayCopyOrForward = (m: M): boolean => m.kind !== 'viewonce' && m.kind !== 'snap';
/** Photos and videos can go view-once only where they are sealed on this phone (e2eeMedia, not v3 Sealed): elsewhere their buttons are hidden. */
export const onceMediaHidden = (o: { viewOnce: boolean; once: OnceChoice; sealedMedia: boolean }): boolean => o.viewOnce && o.once === 'sealed' && !o.sealedMedia;
