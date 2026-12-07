// The extra send modes under the chat composer (Poll, View once, Send later): which ones this chat offers.
// Send later needs features.sendLater: the server refuses a planned message while it is off (403), so the app doesn't offer it
// (bg vibeloop9's find). Never in a sealed chat (planned messages wait on the server), and View once follows viewOnceChoice.
import type { OnceChoice } from './sealedOnce';

export type ComposeMode = 'poll' | 'viewonce' | 'later';
export const COMPOSE_CHIPS: readonly [ComposeMode, string, string][] = [['poll', 'Poll', 'poll'], ['viewonce', 'View once', 'eye'], ['later', 'Send later', 'clock']];

export function composeChips(o: { sealedOn: boolean; once: OnceChoice; laterOn: boolean; onceOn: boolean }): [ComposeMode, string, string][] {
  return COMPOSE_CHIPS.filter(([k]) => !(k === 'later' && (o.sealedOn || !o.laterOn)) && !(k === 'viewonce' && (!o.onceOn || o.once === 'hidden')));
}
