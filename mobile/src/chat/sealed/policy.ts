// When Sealed is on, a text either goes out sealed or not at all — never as plaintext. Pure so it can be tested.
export type Gate = { sealedOn: boolean; scheduled: boolean; supported: boolean; ready: boolean };
/** null = go ahead and seal; a string = don't send, show this. Undefined `ready` is checked only when the rest pass. */
export function sealedBlock(g: Gate): string | null {
  if (!g.sealedOn) return null;
  if (g.scheduled) return "Sealed chats can't be scheduled yet";
  if (!g.supported) return 'Sealed needs the web app for now — message not sent';
  if (!g.ready) return "Sealed isn't ready on this device — message not sent";
  return null;
}

/** Everything that isn't a sealed text (files, photos, voice notes, polls, cards, timers…) goes through chat.send, which
 *  would be unsealed. While Sealed is on, those are refused with this message instead of going out quietly. */
export const NOT_SEALED_YET = "Only text is sealed for now — this wasn't sent";
export const TEXT_NOT_SEALED = "Sealed is on and this chat can't be encrypted here — this wasn't sent";
export function unsealedSendBlock(sealedOn: boolean, kind = ''): string | null { return !sealedOn ? null : kind === 'text' ? TEXT_NOT_SEALED : NOT_SEALED_YET; }
