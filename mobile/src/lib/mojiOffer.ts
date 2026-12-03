// R151: VibeMoji that staff took out of the pickers (GET /app-config vibemojiHidden). Only choosing is limited: sent messages, given reactions and the
// person's own pack keep showing. An older server sends no list: nothing is hidden.
import { useConfig } from './config';
import { offered } from './mojiHidden';
export const useHiddenMoji = (): unknown => useConfig(c => (c.cfg as any)?.vibemojiHidden);
export { offered };
