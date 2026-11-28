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
