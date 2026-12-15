// RAJI Duet in a 1:1 Hush chat: what to show, and the words of the message that goes into the chat. Pure, so it can be tested.
// Server: GET/PUT /rji/duet/{convId}, POST /rji/duet/{convId}/ask (backend/app/rji_tools.py). All three switches are OFF by default.
export type DuetState = { you: boolean; other: boolean; active: boolean; note?: string; group?: boolean; canChange?: boolean };
export const DUET_SWITCHES = ['rji', 'rjiTools', 'rjiDuet'] as const;
export const DUET_Q_MAX = 600;

/** Shown only when all three switches are on, in a chat of two people; in a group also features.rjiGroupHelp (OFF). */
export const duetShown = (features: Record<string, unknown> | null | undefined, conv: { group?: boolean } | null | undefined): boolean =>
  !!features && !!conv && (!conv.group || features.rjiGroupHelp === true) && DUET_SWITCHES.every(k => features[k] === true);

/** The line under the toggle: who has turned it on so far. */
export function duetSub(st: DuetState | null, other: string): string {
  if (st?.group) return st.active ? 'On for this group' : st.canChange ? 'Turn it on so members can ask RAJI here' : 'The group’s owner or an admin can turn this on';
  if (!st) return 'RAJI joins only when both of you turn this on';
  if (st.active) return 'On for both of you';
  if (st.you) return `Waiting for ${other} to turn it on too`;
  if (st.other) return `${other} turned it on. Turn it on to let RAJI join`;
  return 'RAJI joins only when both of you turn this on';
}

export const duetCanAsk = (st: DuetState | null, q: string, busy: boolean): boolean => !!st?.active && !busy && q.trim().length >= 2 && q.trim().length <= DUET_Q_MAX;

/** The chat message: always says it was written by AI and what was asked, so the other person sees both. */
export const duetPost = (q: string, answer: string): string => `RAJI (AI-written)\nAsked: ${q.trim()}\n\n${answer.trim()}`;

export const DUET_PRIVACY = 'RAJI does not read this chat. It sees only the question you type here.';
